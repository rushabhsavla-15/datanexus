import { TableScroll } from '@/components/ui/table'
import { MobileNavigation } from '@/components/layout/Sidebar'
import { useEffect, useMemo, useState } from 'react'
import { BarChart3, Download, RefreshCw } from 'lucide-react'

import { apiFetch, downloadFile } from '@/api/client'
import { useAuth } from '@/lib/auth'
import { AnnotationActivityPanel } from './AnnotationActivityPanel'

type Value = string | number | null
type Row = Record<string, Value>
type Report = {
  first: string
  coverage_start: string | null
  detail_limit: number
  last: string
  timezone: string
  activity_through: string
  generated_at: string
  activity: Row[]
  previous_period?: Row
  comparison_period?: { first: string; last: string }
  snapshot: Row[] | null
  duration: Row
  quality: Row
  tasks: Row[]
  decisions: Row[]
  reasons: Row[]
  trend: Row[]
}
type History = { report_date: string; generated_at: string; projects: number; annotators: number }
type Tab = 'Annotation activity' | 'Overview' | 'Annotators' | 'Projects' | 'Task duration' | 'Quality & rework' | 'Daily history'

const endpoint = '/api/v1/reports'
const baseTabs: Tab[] = ['Overview', 'Annotation activity', 'Annotators', 'Projects', 'Task duration', 'Quality & rework']
const flow = ['allocated', 'submitted', 'validated', 'rejected', 'sent_for_rework', 'resubmitted']
const contributionMetrics = [...flow, 'pending_validation', 'pending_rework', 'unfinished_allocated']
const backlog = ['eligible', 'allocated', 'validated', 'pending_validation', 'pending_transfer', 'pending_rework', 'unfinished_allocated', 'unallocated', 'completion_percentage']
const labels: Record<string, string> = {
  active_projects: 'Active projects', active_annotators: 'Active annotators',
  sent_for_rework: 'Sent for re-annotation', resubmitted: 'Re-annotation completed',
  unfinished_allocated: 'Unfinished allocated', unallocated: 'Unallocated',
  elapsed_seconds_per_image: 'Elapsed time per image', timestamp: 'Event time',
}

const label = (key: string) => labels[key] ?? key.replaceAll('_', ' ').replace(/^./, (v) => v.toUpperCase())
const display = (value: Value | undefined, key = '') => {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value !== 'number') return value
  if (key.endsWith('_percentage')) return `${value.toLocaleString(undefined, { maximumFractionDigits: 1 })}%`
  if (key.includes('seconds')) {
    if (value < 60) return `${Math.round(value)}s`
    if (value < 3600) return `${Math.round(value / 60)}m`
    return `${(value / 3600).toFixed(1)}h`
  }
  return value.toLocaleString(undefined, { maximumFractionDigits: 1 })
}

const panel = 'min-w-0 rounded-xl border border-line-subtlest bg-bg-surface p-3 sm:p-5'
const control = 'rounded-md border border-line-subtlest bg-bg-surface px-3 py-2 text-sm text-txt disabled:opacity-50'
const action = 'rounded-md bg-primary px-3 py-2 text-sm font-semibold text-txt-button-invert disabled:opacity-50'

function Table({ title, columns, rows }: { title: string; columns: string[]; rows: Row[] }) {
  const [order, setOrder] = useState<{ key: string; asc: boolean }>()
  const [page, setPage] = useState(0)
  const ordered = useMemo(() => {
    if (!order) return rows
    return [...rows].sort((a, b) => {
      const x = a[order.key], y = b[order.key]
      return (typeof x === 'number' && typeof y === 'number'
        ? x - y : String(x ?? '').localeCompare(String(y ?? ''))) * (order.asc ? 1 : -1)
    })
  }, [order, rows])
  const current = Math.min(page, Math.max(0, Math.ceil(rows.length / 20) - 1))
  return <section className={panel}>
    <h2 className="mb-3 text-lg font-semibold">{title}</h2>
    {!rows.length ? <p className="text-sm text-txt-subtler">No records for this selection.</p> :
      <TableScroll>
        <table className="w-full text-left text-sm">
          <thead className="border-y border-line-subtlest bg-bg-sunken"><tr>{columns.map(key =>
            <th key={key} scope="col" className="whitespace-nowrap px-3 py-2"
              aria-sort={order?.key === key ? (order.asc ? 'ascending' : 'descending') : 'none'}>
              <button onClick={() => { setPage(0); setOrder({ key, asc: order?.key !== key || !order.asc }) }}>{label(key)}</button>
            </th>)}</tr></thead>
          <tbody>{ordered.slice(current * 20, current * 20 + 20).map((row, index) =>
            <tr key={index} className="border-b border-line-subtlest">{columns.map(key =>
              <td className="px-3 py-2 align-top" key={key}>{display(row[key], key)}</td>)}</tr>)}</tbody>
        </table>
      </TableScroll>}
    {rows.length > 20 && <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
      <button className={control} disabled={!current} onClick={() => setPage(current - 1)}>Previous</button>
      <span>{current * 20 + 1}–{Math.min(rows.length, (current + 1) * 20)} of {rows.length}</span>
      <button className={control} disabled={(current + 1) * 20 >= rows.length} onClick={() => setPage(current + 1)}>Next</button>
    </div>}
  </section>
}

function Bars({ title, values, scale }: { title: string; values: [string, number][]; scale?: number }) {
  const maximum = scale ?? Math.max(1, ...values.map(([, value]) => value))
  return <section className={panel}>
    <h2 className="mb-3 text-lg font-semibold">{title}</h2>
    {values.map(([name, value], index) => <div key={index} className="mb-2 grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 text-sm sm:grid-cols-[minmax(7rem,9rem)_minmax(0,1fr)_auto]">
      <span className="wrap-anywhere">{name}</span><div className="col-span-full row-start-2 h-2 min-w-0 rounded bg-bg-sunken sm:col-span-1 sm:row-start-auto"><div className="h-full rounded bg-primary" style={{ width: `${100 * value / maximum}%` }} /></div>
      <span className="text-right tabular-nums">{value.toLocaleString()}</span>
    </div>)}
  </section>
}

export function ReportsPage() {
  const { user } = useAuth()
  const management = ['ADMIN', 'SUPER_ADMIN', 'MANAGER', 'ANNOTATION_MANAGER'].includes(user?.role ?? '')
  const [tab, setTab] = useState<Tab>('Overview')
  const [first, setFirst] = useState('')
  const [last, setLast] = useState('')
  const [comparison, setComparison] = useState<'week' | 'month' | ''>('')
  const [project, setProject] = useState('')
  const [annotator, setAnnotator] = useState('')
  const [reportType, setReportType] = useState('management')
  const [search, setSearch] = useState('')
  const [report, setReport] = useState<Report>()
  const [projects, setProjects] = useState<Row[]>([])
  const [annotators, setAnnotators] = useState<Row[]>([])
  const [history, setHistory] = useState<History[]>([])
  const [hasMoreReports, setHasMoreReports] = useState(false)
  const [historyDay, setHistoryDay] = useState('')
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const query = useMemo(() => ({
    ...(first ? { first } : {}), ...(last ? { last } : {}),
    ...(project ? { project_id: project } : {}), ...(annotator ? { annotator_id: annotator } : {}),
  }), [first, last, project, annotator])
  useEffect(() => {
    let active = true
    setBusy(true)
    setError('')
    apiFetch<Report>(historyDay ? `${endpoint}/history/${historyDay}` : `${endpoint}/overview`, { query: { ...query, ...(!historyDay && comparison ? { comparison } : {}) } })
      .then(data => {
        if (active) setReport(data)
      })
      .catch(error => { if (active) { setReport(undefined); setError(error.message) } })
      .finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [historyDay, query, refresh, comparison])

  useEffect(() => {
    apiFetch<{ projects: Row[]; annotators: Row[] }>(`${endpoint}/filters`)
      .then(data => { setProjects(data.projects); setAnnotators(data.annotators) })
      .catch(error => setError(error.message))
  }, [])
  useEffect(() => {
    if (management) apiFetch<History[]>(`${endpoint}/history`).then(records => {
      setHistory(records)
      setHasMoreReports(records.length === 30)
    }).catch(error => setError(error.message))
  }, [management, refresh])

  const totals = report?.activity.find(row => row.level === 'total') ?? {}
  const snapshot = report?.snapshot?.find(row => row.is_total === 1) ?? {}
  const comparisonScale = Math.max(1, ...flow.flatMap(key => [Number(totals[key] ?? 0), Number(report?.previous_period?.[key] ?? 0)]))
  const singleDate = (first || report?.first) === (last || report?.last) ? (first || report?.first) : undefined
  const tabs = management ? [...baseTabs, 'Daily history' as const] : baseTabs
  const matching = (rows: Row[]) => rows.filter(row => [row.annotator_name, row.project_name]
    .some(text => String(text ?? '').toLowerCase().includes(search.toLowerCase())) || !search)

  function preset(days: number, offset = 0) {
    const date = new Date(`${report?.last ?? new Date().toISOString().slice(0, 10)}T12:00:00Z`)
    const today = report?.timezone
      ? new Intl.DateTimeFormat('en-CA', { timeZone: report.timezone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
      : date.toISOString().slice(0, 10)
    date.setTime(Date.parse(`${today}T12:00:00Z`))
    date.setUTCDate(date.getUTCDate() - offset)
    setLast(date.toISOString().slice(0, 10))
    date.setUTCDate(date.getUTCDate() - days + 1)
    setFirst(date.toISOString().slice(0, 10))
    setHistoryDay('')
    setComparison('')
  }

  async function download(format: string) {
    const dates = comparison && report && !historyDay ? { first: report.first, last: report.last } : {}
    const params = new URLSearchParams({ ...query, ...dates, format, report_type: reportType })
    const path = historyDay ? `${endpoint}/history/${historyDay}/download` : `${endpoint}/download`
    try { await downloadFile(`${path}?${params}`, `datanexus-${report?.first}-${report?.last}.${format}`) }
    catch (error) { setError(error instanceof Error ? error.message : 'Download failed') }
  }

  async function loadOlderReports() {
    try {
      const records = await apiFetch<History[]>(`${endpoint}/history`, { query: { before: history.at(-1)?.report_date } })
      setHistory(current => [...current, ...records.filter(item => !current.some(row => row.report_date === item.report_date))])
      setHasMoreReports(records.length === 30)
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Could not load older reports')
    }
  }

  async function generate() {
    const day = historyDay || singleDate
    if (!day) return
    try {
      await apiFetch(`${endpoint}/generate`, { method: 'POST', body: { report_date: day, regenerate: Boolean(historyDay) } })
      setNotice('Report queued. Refresh daily history to check for the completed report.')
    } catch (error) { setError(error instanceof Error ? error.message : 'Generation failed') }
  }

  return <main className="w-full space-y-5 page-gutter">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0"><div className="flex items-center gap-2"><MobileNavigation /><h1 className="flex min-w-0 items-center gap-2 text-xl font-bold sm:text-2xl"><BarChart3 className="size-6 shrink-0 text-primary" /> Reports &amp; Analytics</h1></div>
        <p className="mt-1 text-sm text-txt-subtler">Daily annotation activity, project backlog, and review turnaround.</p></div>
      <div className="flex flex-wrap gap-2">
        <select aria-label="Download report type" className={control} value={reportType} onChange={e => setReportType(e.target.value)}>
          <option value="management">Management report</option><option value="annotators">Annotator report</option>
          <option value="projects">Project report</option><option value="summary">Executive summary</option>
        </select>{['pdf', 'xlsx', 'csv'].map(format =>
        <button key={format} disabled={busy || !report} onClick={() => download(format)} className={control}>
          <Download className="mr-1 inline size-4" /> {format.toUpperCase()}
        </button>)}</div>
    </header>
    <section className={`${panel} space-y-3`}>
      <div className="flex flex-wrap items-end gap-3">
        <label className="grid min-w-0 max-w-full text-sm [&>select]:w-full">From<input aria-label="From" className={control} type="date" value={first || report?.first || ''} onChange={e => { setHistoryDay(''); setComparison(''); setFirst(e.target.value) }} /></label>
        <label className="grid min-w-0 max-w-full text-sm [&>select]:w-full">To<input aria-label="To" className={control} type="date" value={last || report?.last || ''} onChange={e => { setHistoryDay(''); setComparison(''); setLast(e.target.value) }} /></label>
        <label className="grid min-w-0 max-w-full text-sm [&>select]:w-full">Project<select aria-label="Project" className={control} value={project} onChange={e => setProject(e.target.value)}>
          <option value="">All accessible projects</option>{projects.map(row => <option key={row.id} value={String(row.id)}>{row.name}</option>)}
        </select></label>
        <label className="grid min-w-0 max-w-full text-sm [&>select]:w-full">Annotator<select aria-label="Annotator" className={control} value={annotator} onChange={e => setAnnotator(e.target.value)}>
          <option value="">All accessible annotators</option>{annotators.map(row => <option key={row.id} value={String(row.id)}>{row.name}</option>)}
        </select></label>
        <button aria-label="Refresh reports" className={control} onClick={() => setRefresh(n => n + 1)}><RefreshCw className="size-4" /></button>
        {management && <button className={action} disabled={!historyDay && !singleDate} onClick={generate}>{historyDay ? 'Regenerate daily report' : 'Generate daily report'}</button>}
      </div>
      <div className="flex flex-wrap gap-2">{([['Today', 1, 0], ['Yesterday', 1, 1], ['Last 7 days', 7, 0], ['Last 30 days', 30, 0]] as const).map(([name, days, offset]) =>
        <button key={name} className={control} onClick={() => preset(days, offset)}>{name}</button>)}
        {(['week', 'month'] as const).map(period => <button key={period} className={control} aria-pressed={comparison === period}
          onClick={() => { setFirst(''); setLast(''); setHistoryDay(''); setComparison(period) }}>This {period} vs last {period}</button>)}
      </div>
      {historyDay && <p className="text-sm">Stored report for {historyDay}. <button className="underline" onClick={() => setHistoryDay('')}>Return to live analytics</button></p>}
      {report && <p className="text-xs text-txt-subtler">Activity through {new Date(report.activity_through).toLocaleString(undefined, { timeZone: report.timezone })} ({report.timezone}).</p>}
    </section>
    <nav aria-label="Report sections" className="flex flex-wrap gap-2">{tabs.map(name =>
      <button key={name} onClick={() => { if (name === 'Annotation activity') setHistoryDay(''); setTab(name) }} aria-pressed={tab === name} className={tab === name ? action : control}>{name}</button>)}</nav>
    {error && <p role="alert" className="rounded border border-red-300 p-3 text-sm">{error}</p>}
    {notice && <p role="status" className="text-sm">{notice}</p>}
    {busy && <p role="status" className="text-sm">Loading report…</p>}
    {report?.coverage_start && report.first <= report.coverage_start.slice(0, 10) &&
      <p className="text-xs text-txt-subtler">Complete review and rework tracking began {new Date(report.coverage_start).toLocaleString(undefined, { timeZone: report.timezone })}. Earlier periods may have partial records.</p>}
    {report && (report.tasks.length >= report.detail_limit || report.decisions.length >= report.detail_limit) &&
      <p className="text-xs text-txt-subtler">Details show up to {report.detail_limit.toLocaleString()} recent rows per section. Narrow the dates or filters for more detail.</p>}
    {tab === 'Daily history' && <section className={panel}>
      <h2 className="mb-3 text-lg font-semibold">Stored daily reports</h2>
      {!history.length && <p className="text-sm">No daily reports generated yet.</p>}
      <div className="divide-y divide-line-subtlest">{history.map(item => <div key={item.report_date} className="flex flex-wrap items-center justify-between gap-3 py-2 text-sm">
        <b>{item.report_date}</b><span>Daily management report</span><span>{item.projects ?? 0} projects · {item.annotators ?? 0} annotators with activity</span><span>{new Date(item.generated_at).toLocaleString(undefined, { timeZone: report?.timezone })}</span>
        <button className={control} onClick={() => { setProject(''); setAnnotator(''); setHistoryDay(item.report_date); setTab('Overview') }}>Open report</button>
      </div>)}</div>
      {hasMoreReports && <button className={control} onClick={loadOlderReports}>Load older reports</button>}
    </section>}
    {tab === 'Annotation activity' && <AnnotationActivityPanel
      query={comparison && report ? { ...query, first: report.first, last: report.last } : query}
      zone={report?.timezone} selectAnnotator={setAnnotator} selectProject={setProject} />}
    {!busy && report && tab === 'Overview' && <>
      <div className="summary-grid gap-3">{[
        ['Active projects', snapshot.active_projects], ['Active annotators', snapshot.active_annotators],
        ...flow.slice(0, 4).map(key => [label(key), totals[key]]),
        ['Re-annotation pending', snapshot.pending_rework], ['Unfinished allocated', snapshot.unfinished_allocated],
      ].map(([name, value]) => <div className={panel} key={String(name)}>
        <p className="text-sm text-txt-subtler">{name}</p><strong className="text-2xl tabular-nums">{display(value)}</strong>
      </div>)}</div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Bars title="Daily activity" scale={comparisonScale} values={flow.map(key => [label(key), Number(totals[key] ?? 0)])} />
        {report.previous_period && <Bars title={report.comparison_period ? `Previous period · ${report.comparison_period.first} to ${report.comparison_period.last}` : 'Previous period'} scale={comparisonScale} values={flow.map(key => [label(key), Number(report.previous_period?.[key] ?? 0)])} />}
      </div>
      <Table title={historyDay ? 'Snapshot captured when generated' : 'Current backlog snapshot'} columns={backlog} rows={Object.keys(snapshot).length ? [snapshot] : []} />
      <Table title="Daily activity trend" columns={['date', 'action', 'images']}
        rows={report.trend.filter(row => ['ALLOCATED', 'SUBMITTED', 'VALIDATED', 'REJECTED', 'RESUBMITTED', 'REWORK_DISPATCHED'].includes(String(row.action)))} />
    </>}
    {!busy && report && (tab === 'Annotators' || tab === 'Projects') && <>
      <label className="grid max-w-sm text-sm">Search names<input className={control} value={search} onChange={e => setSearch(e.target.value)} /></label>
      <Table title={tab === 'Annotators' ? 'Annotator activity' : 'Project activity'} columns={[tab === 'Annotators' ? 'annotator_name' : 'project_name', ...contributionMetrics]}
        rows={matching(report.activity.filter(row => row.level === (tab === 'Annotators' ? 'annotator' : 'project')))} />
      <Table title="Annotator contributions by project" columns={['project_name', 'annotator_name', ...contributionMetrics]}
        rows={matching(report.activity.filter(row => row.level === 'contribution'))} />
      {tab === 'Projects' && <Table title="Project backlog" columns={['project_name', ...backlog, 'active_annotators', 'completed_annotators']}
        rows={matching((report.snapshot ?? []).filter(row => row.level === 'project'))} />}
    </>}
    {!busy && report && tab === 'Task duration' && <>
      <p className="text-sm text-txt-subtler">Durations use recorded workflow events. Active working time and deadlines are unavailable.</p>
      <Table title="Elapsed completion time" columns={Object.keys(report.duration)} rows={Object.keys(report.duration).length ? [report.duration] : []} />
      <Table title="Completed assignments" columns={['task_id', 'project_name', 'annotator_name', 'created_at', 'claimed_at', 'started_at', 'submitted_at', 'validated_at', 'completed_at', 'calendar_days', 'annotation_seconds', 'elapsed_seconds']} rows={report.tasks} />
    </>}
    {!busy && report && tab === 'Quality & rework' && <>
      <div className="grid gap-4 lg:grid-cols-2">
        {typeof report.quality.final_acceptance_percentage === 'number' && <Bars title="Latest review outcomes in period"
          scale={100} values={[
            ['Accepted (%)', Math.round(report.quality.final_acceptance_percentage)],
            ['Rejected (%)', 100 - Math.round(report.quality.final_acceptance_percentage)],
          ]} />}
        {report.trend.some(row => row.action === 'RESUBMITTED') && <Bars title="Re-annotation resubmissions"
          values={report.trend.filter(row => row.action === 'RESUBMITTED').slice(-14).map(row => [String(row.date), Number(row.images)])} />}
      </div>
      <Table title="Quality and turnaround" columns={Object.keys(report.quality)} rows={Object.keys(report.quality).length ? [report.quality] : []} />
      {report.reasons.length > 0 && <Bars title="Most frequent rejection reasons"
        values={report.reasons.slice(0, 5).map(row => [String(row.reason), Number(row.attempts)])} />}
      <Table title="Rejection reasons" columns={['reason', 'attempts']} rows={report.reasons} />
      <Table title="Review and re-annotation history" columns={['project_name', 'annotator_name', 'assignment_id', 'file_id', 'action', 'reason', 'created_at', 'turnaround_seconds']} rows={report.decisions} />
    </>}
  </main>
}
