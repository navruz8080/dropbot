import { useMemo, useState } from 'react'
import { ChevronRight, Download, Info, ShieldAlert } from 'lucide-react'
import PageHeader from '../components/PageHeader'
import useApi from '../hooks/useApi'
import { useT } from '../i18n/LanguageContext'
import { hapticTap } from '../lib/haptics'
import { SHOPS, getPlatform, resolveShopAction, downloadApk, openExternal } from '../lib/shops'
import LabStagger from '../motion/LabStagger'

function formatMb(bytes) {
  if (!bytes) return ''
  return `${(bytes / 1024 / 1024).toFixed(0)} MB`
}

/**
 * Артворк из стора приходит полным квадратом — скругление накладываем сами.
 * Если файл не отдался, показываем прежний значок с буквами, чтобы в списке
 * не осталось пустой дырки.
 */
function ShopIcon({ shop }) {
  const [failed, setFailed] = useState(false)

  if (shop.icon && !failed) {
    return (
      <img
        src={shop.icon}
        alt=""
        width={44}
        height={44}
        onError={() => setFailed(true)}
        className="w-11 h-11 rounded-xl flex-shrink-0 object-cover"
        style={{ border: '1px solid var(--border)' }}
      />
    )
  }

  return (
    <span
      className="w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0 text-white font-black"
      style={{ background: shop.color, fontSize: shop.mark.length > 2 ? 12 : 15 }}
    >
      {shop.mark}
    </span>
  )
}

function ShopRow({ shop, action, apkInfo, last, t }) {
  const isApk = action.kind === 'apk'

  const label = {
    appstore: t('shops_open_appstore'),
    play: t('shops_open_play'),
    web: t('shops_open_web'),
    apk: t('shops_download_apk', { size: formatMb(apkInfo?.size) }),
  }[action.kind]

  const onClick = () => {
    hapticTap()
    if (isApk) downloadApk(shop.apk, `${shop.id}.apk`)
    else openExternal(action.url)
  }

  return (
    <button
      type="button"
      data-lab=""
      onClick={onClick}
      className={`air-row w-full flex items-center gap-3 px-4 py-3.5 text-left active:opacity-80 ${last ? '' : 'border-b'}`}
      style={{ borderColor: 'var(--border)' }}
    >
      <ShopIcon shop={shop} />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
          {shop.name}
        </span>
        <span className="block text-xs mt-0.5" style={{ color: 'var(--tg-hint)' }}>
          {label}
        </span>
      </span>
      {isApk
        ? <Download size={18} style={{ color: shop.color }} className="flex-shrink-0" />
        : <ChevronRight size={18} style={{ color: 'var(--tg-hint)' }} className="flex-shrink-0" />}
    </button>
  )
}

export default function Shops() {
  const { t } = useT()
  const platform = useMemo(() => getPlatform(), [])
  /* Что реально загружено на сервер: без этого кнопка скачивания вела бы в 404. */
  const { data: apk } = useApi('apps/apk')

  const rows = useMemo(
    () => SHOPS.flatMap(shop => {
      if (shop.androidOnly && platform !== 'android') return []
      const action = resolveShopAction(shop, platform, !!apk?.[shop.apk])
      if (shop.androidOnly && action.kind !== 'apk') return []
      return [{ shop, action }]
    }),
    [platform, apk],
  )

  const hasApk = rows.some(r => r.action.kind === 'apk')

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('shops_title')} subtitle={t('shops_sub')} />

      <LabStagger className="px-4 flex flex-col gap-4">
        <div className="card overflow-hidden air-split">
          {rows.map(({ shop, action }, i) => (
            <ShopRow
              key={shop.id}
              shop={shop}
              action={action}
              apkInfo={apk?.[shop.apk]}
              last={i === rows.length - 1}
              t={t}
            />
          ))}
        </div>

        {hasApk && (
          <div data-lab="" className="flex items-start gap-2.5 rounded-xl p-3"
               style={{ background: '#f59e0b18', border: '1px solid #f59e0b40' }}>
            <ShieldAlert size={16} style={{ color: '#f59e0b' }} className="flex-shrink-0 mt-0.5" />
            <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-text)' }}>
              {t('shops_apk_warn')}
            </p>
          </div>
        )}

        <div data-lab="" className="card flex items-start gap-2.5 p-4">
          <Info size={16} style={{ color: 'var(--tg-hint)' }} className="flex-shrink-0 mt-0.5" />
          <p className="text-sm leading-relaxed" style={{ color: 'var(--tg-text)' }}>
            {t('shops_hint')}
          </p>
        </div>
      </LabStagger>
    </div>
  )
}
