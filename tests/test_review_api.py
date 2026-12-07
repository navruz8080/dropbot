"""Отзывы в API: отказы с понятной причиной, оповещение о низкой оценке, доступ в админку."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from services import review_store
from webapp.api import admin_reviews, reviews

USER = SimpleNamespace(id=111)
SAVED = {"id": 7, "published": True, "low": False, "full_name": "Ярашева Зарафшон", "user_code": "KH1", "pvz": "Худжанд"}


class SubmitTests(unittest.IsolatedAsyncioTestCase):
    async def test_rating_out_of_range_is_rejected(self):
        for bad in (0, 6, -1):
            with self.assertRaises(HTTPException) as caught:
                await reviews.submit_review(reviews.SubmitReviewRequest(rating=bad), USER)
            self.assertEqual(caught.exception.status_code, 400)
            self.assertEqual(caught.exception.detail["code"], "rating")

    async def test_long_comment_is_rejected_not_cut(self):
        body = reviews.SubmitReviewRequest(rating=5, comment="я" * 501)
        with patch.object(review_store, "submit", new=AsyncMock()) as submit:
            with self.assertRaises(HTTPException) as caught:
                await reviews.submit_review(body, USER)
        self.assertEqual(caught.exception.status_code, 400)
        self.assertEqual(caught.exception.detail["code"], "long")
        submit.assert_not_awaited()

    async def test_good_review_is_saved_without_alert(self):
        with patch.object(review_store, "submit", new=AsyncMock(return_value=SAVED)) as submit, \
                patch.object(reviews, "notify_admins_low_review", new=AsyncMock()) as alert:
            result = await reviews.submit_review(
                reviews.SubmitReviewRequest(rating=5, comment="  Быстро  ", package_id=99), USER
            )
        self.assertEqual(result, {"ok": True, "published": True})
        submit.assert_awaited_once_with(111, 5, "Быстро")
        alert.assert_not_awaited()

    async def test_empty_comment_becomes_none(self):
        with patch.object(review_store, "submit", new=AsyncMock(return_value=SAVED)) as submit:
            await reviews.submit_review(reviews.SubmitReviewRequest(rating=4, comment="   "), USER)
        submit.assert_awaited_once_with(111, 4, None)

    async def test_low_review_alerts_admins(self):
        saved = {**SAVED, "published": False, "low": True}
        with patch.object(review_store, "submit", new=AsyncMock(return_value=saved)), \
                patch.object(reviews, "notify_admins_low_review", new=AsyncMock()) as alert:
            result = await reviews.submit_review(reviews.SubmitReviewRequest(rating=2, comment="Долго"), USER)
        self.assertEqual(result, {"ok": True, "published": False})
        alert.assert_awaited_once_with(2, "Долго", "Ярашева Зарафшон", "KH1", "Худжанд")

    async def test_alert_failure_does_not_fail_the_client(self):
        saved = {**SAVED, "published": False, "low": True}
        with patch.object(review_store, "submit", new=AsyncMock(return_value=saved)), \
                patch.object(reviews, "notify_admins_low_review", new=AsyncMock(side_effect=RuntimeError("net"))), \
                self.assertLogs(reviews.logger, level="ERROR"):
            result = await reviews.submit_review(reviews.SubmitReviewRequest(rating=1, comment="Плохо"), USER)
        self.assertTrue(result["ok"])

    async def test_second_rating_for_same_pickup_is_409(self):
        error = review_store.ReviewError(review_store.ALREADY_RATED)
        with patch.object(review_store, "submit", new=AsyncMock(side_effect=error)):
            with self.assertRaises(HTTPException) as caught:
                await reviews.submit_review(reviews.SubmitReviewRequest(rating=5), USER)
        self.assertEqual(caught.exception.status_code, 409)
        self.assertEqual(caught.exception.detail["code"], "done")

    async def test_nothing_to_rate_is_404(self):
        error = review_store.ReviewError(review_store.NOTHING_TO_RATE)
        with patch.object(review_store, "submit", new=AsyncMock(side_effect=error)):
            with self.assertRaises(HTTPException) as caught:
                await reviews.submit_review(reviews.SubmitReviewRequest(rating=5), USER)
        self.assertEqual(caught.exception.status_code, 404)
        self.assertEqual(caught.exception.detail["code"], "nothing")


class LegacyFeedTests(unittest.IsolatedAsyncioTestCase):
    async def test_published_gives_short_names_only(self):
        feed = {"items": [{"id": 1, "name": "Ярашева З.", "rating": 5, "comment": "Ок", "created_at": None}]}
        with patch.object(review_store, "feed", new=AsyncMock(return_value=feed)):
            items = await reviews.get_published_reviews(USER)
        self.assertEqual([item.full_name for item in items], ["Ярашева З."])


class AdminTests(unittest.IsolatedAsyncioTestCase):
    async def test_non_admin_is_refused_everywhere(self):
        calls = (
            lambda: admin_reviews.admin_reviews("wait", 0, 30, USER),
            lambda: admin_reviews.admin_review_publish(1, admin_reviews.PublishRequest(published=True), USER),
            lambda: admin_reviews.admin_review_reply(1, admin_reviews.ReplyRequest(text="Спасибо"), USER),
        )
        with patch.object(admin_reviews, "is_bot_admin", return_value=False), \
                patch.object(review_store, "admin_list", new=AsyncMock()) as listed, \
                patch.object(review_store, "set_published", new=AsyncMock()) as published, \
                patch.object(review_store, "set_reply", new=AsyncMock()) as replied:
            for call in calls:
                with self.assertRaises(HTTPException) as caught:
                    await call()
                self.assertEqual(caught.exception.status_code, 403)
        listed.assert_not_awaited()
        published.assert_not_awaited()
        replied.assert_not_awaited()

    async def test_unknown_filter_is_400(self):
        with patch.object(admin_reviews, "is_bot_admin", return_value=True):
            with self.assertRaises(HTTPException) as caught:
                await admin_reviews.admin_reviews("1=1", 0, 30, USER)
        self.assertEqual(caught.exception.status_code, 400)

    async def test_missing_review_is_404(self):
        with patch.object(admin_reviews, "is_bot_admin", return_value=True), \
                patch.object(review_store, "set_published", new=AsyncMock(return_value=False)):
            with self.assertRaises(HTTPException) as caught:
                await admin_reviews.admin_review_publish(5, admin_reviews.PublishRequest(published=False), USER)
        self.assertEqual(caught.exception.status_code, 404)

    async def test_first_reply_notifies_author_once(self):
        with patch.object(admin_reviews, "is_bot_admin", return_value=True), \
                patch.object(review_store, "set_reply", new=AsyncMock(return_value={"user_id": 42, "first": True})) as saved, \
                patch.object(admin_reviews, "notify_author_reply", new=AsyncMock()) as note:
            await admin_reviews.admin_review_reply(9, admin_reviews.ReplyRequest(text=" Спасибо! "), USER)
        saved.assert_awaited_once_with(9, "Спасибо!", 111)
        note.assert_awaited_once_with(42, 9)

    async def test_edited_reply_does_not_notify_again(self):
        with patch.object(admin_reviews, "is_bot_admin", return_value=True), \
                patch.object(review_store, "set_reply", new=AsyncMock(return_value={"user_id": 42, "first": False})), \
                patch.object(admin_reviews, "notify_author_reply", new=AsyncMock()) as note:
            await admin_reviews.admin_review_reply(9, admin_reviews.ReplyRequest(text="Исправили"), USER)
        note.assert_not_awaited()

    async def test_empty_reply_clears_it(self):
        with patch.object(admin_reviews, "is_bot_admin", return_value=True), \
                patch.object(review_store, "set_reply", new=AsyncMock(return_value={"user_id": 42, "first": False})) as saved, \
                patch.object(admin_reviews, "notify_author_reply", new=AsyncMock()) as note:
            await admin_reviews.admin_review_reply(9, admin_reviews.ReplyRequest(text="  "), USER)
        saved.assert_awaited_once_with(9, None, 111)
        note.assert_not_awaited()

    async def test_long_reply_is_400(self):
        with patch.object(admin_reviews, "is_bot_admin", return_value=True), \
                patch.object(review_store, "set_reply", new=AsyncMock()) as saved:
            with self.assertRaises(HTTPException) as caught:
                await admin_reviews.admin_review_reply(9, admin_reviews.ReplyRequest(text="я" * 501), USER)
        self.assertEqual(caught.exception.status_code, 400)
        saved.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
