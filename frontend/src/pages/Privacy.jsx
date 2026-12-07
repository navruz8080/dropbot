import PageHeader from '../components/PageHeader'
import { useT } from '../i18n/LanguageContext'
import LabStagger from '../motion/LabStagger'

const SECTIONS = ['who', 'what', 'why', 'share', 'bonus', 'hold', 'keep', 'rights', 'kids', 'change']

export default function Privacy() {
  const { t } = useT()

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('privacy_title')} subtitle={t('privacy_updated')} />
      <LabStagger className="px-4 flex flex-col gap-3" step={40}>
        <div data-lab="" className="card p-4">
          <p className="text-sm leading-relaxed" style={{ color: 'var(--tg-text)' }}>
            {t('privacy_intro')}
          </p>
        </div>
        {SECTIONS.map((id) => (
          <div key={id} data-lab="" className="card p-4">
            <p className="text-sm font-semibold mb-2" style={{ color: 'var(--tg-text)' }}>
              {t(`privacy_${id}_h`)}
            </p>
            <p className="text-sm leading-relaxed whitespace-pre-wrap" style={{ color: 'var(--tg-hint)' }}>
              {t(`privacy_${id}`)}
            </p>
          </div>
        ))}
      </LabStagger>
    </div>
  )
}
