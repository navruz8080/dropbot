import { Bar, BarChart, CartesianGrid, Line, LineChart, XAxis, YAxis } from 'recharts'
import { ChartContainer, ChartTooltip, ChartTooltipContent } from '../ui/chart'
import { useTheme } from '../ThemeProvider'
import { isNightTheme } from '../../lib/theme'

function fmtDay(iso, locale, long = false) {
  if (!iso) return ''
  const [y, m, d] = String(iso).split('-').map(Number)
  if (!y || !m || !d) return String(iso)
  const dt = new Date(Date.UTC(y, m - 1, d, 12))
  return dt.toLocaleDateString(locale || 'ru-RU', long
    ? { day: 'numeric', month: 'short' }
    : { day: '2-digit', month: '2-digit' })
}

function fmtHour(h) {
  const n = Number(h)
  if (!Number.isFinite(n)) return ''
  return `${String(n).padStart(2, '0')}:00`
}

export default function StatsCharts({ view, ...props }) {
  if (view === 'daily') return <DailyChart {...props} />
  if (view === 'hours') return <HourChart {...props} />
  return null
}

function DailyChart({ rows = [], dateLocale, createdLabel, issuedLabel }) {
  const { theme } = useTheme()
  const night = isNightTheme(theme)
  const created = night ? 'url(#night-created)' : 'var(--chart-a, var(--tg-text))'
  const issued = night ? 'url(#night-issued)' : 'var(--chart-b, var(--brand-blue))'
  return (
    <div className="h-40 w-full">
      <ChartContainer
        config={{
          created: { label: createdLabel, color: night ? '#6aa7ff' : 'var(--chart-a, var(--tg-text))' },
          issued: { label: issuedLabel, color: night ? '#3dd68c' : 'var(--chart-b, var(--brand-blue))' },
        }}
        className="h-full w-full"
      >
        <BarChart data={rows} margin={{ left: 0, right: 4, top: 8, bottom: 0 }} barGap={2}>
          {night && (
            <defs>
              <linearGradient id="night-created" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#f5f5f7" />
                <stop offset="100%" stopColor="#6aa7ff" />
              </linearGradient>
              <linearGradient id="night-issued" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#d8ffe9" />
                <stop offset="100%" stopColor="#3dd68c" />
              </linearGradient>
            </defs>
          )}
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis
            dataKey="date"
            tickLine={false}
            axisLine={false}
            tickMargin={8}
            minTickGap={28}
            tickFormatter={(value) => fmtDay(value, dateLocale)}
          />
          <YAxis width={28} tickLine={false} axisLine={false} allowDecimals={false} />
          <ChartTooltip
            cursor={{ fill: 'var(--tg-bg)', opacity: 0.45 }}
            content={<ChartTooltipContent labelFormatter={(value) => fmtDay(value, dateLocale, true)} />}
          />
          <Bar dataKey="created" fill={created} radius={[3, 3, 0, 0]} maxBarSize={12} isAnimationActive={false} />
          <Bar dataKey="issued" fill={issued} radius={[3, 3, 0, 0]} maxBarSize={12} isAnimationActive={false} />
        </BarChart>
      </ChartContainer>
    </div>
  )
}

function HourChart({ rows = [], dataKey, label, onPick, chartId }) {
  const { theme } = useTheme()
  const night = isNightTheme(theme)
  const stroke = night ? 'url(#night-hour)' : 'var(--chart-b, var(--brand-blue))'
  return (
    <div className="h-32 w-full">
      <ChartContainer
        id={chartId}
        config={{ [dataKey]: { label, color: night ? '#3dd68c' : 'var(--chart-b, var(--brand-blue))' } }}
        className="h-full w-full"
      >
        <LineChart
          data={rows}
          margin={{ left: 0, right: 4, top: 8, bottom: 0 }}
          onClick={(state) => {
            const hour = state?.activePayload?.[0]?.payload?.hour
            if (hour != null && onPick) onPick(hour)
          }}
        >
          {night && (
            <defs>
              <linearGradient id="night-hour" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stopColor="#6aa7ff" />
                <stop offset="50%" stopColor="#3dd68c" />
                <stop offset="100%" stopColor="#f5c451" />
              </linearGradient>
            </defs>
          )}
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis
            dataKey="hour"
            ticks={[0, 6, 12, 18, 23]}
            tickFormatter={fmtHour}
            tickLine={false}
            axisLine={false}
            tickMargin={6}
          />
          <YAxis hide width={0} />
          <ChartTooltip
            content={<ChartTooltipContent indicator="line" labelFormatter={(value) => fmtHour(value)} />}
          />
          <Line
            type="monotone"
            dataKey={dataKey}
            stroke={stroke}
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4, fill: night ? '#3dd68c' : 'var(--chart-b, var(--brand-blue))', stroke: 'var(--tg-bg)', strokeWidth: 2 }}
            isAnimationActive={false}
          />
        </LineChart>
      </ChartContainer>
    </div>
  )
}
