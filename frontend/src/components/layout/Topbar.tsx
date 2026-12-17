import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { NasStatusPill } from '@/components/nas/NasStatusPill'
import { useAuth } from '@/lib/auth'
import { useTheme } from '@/theme/redxColors'
import { MobileNavigation } from '@/components/layout/Sidebar'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { listAssignments } from '@/api/annotation'
import {
  LogOutIcon,
  UserIcon,
  LogInIcon,
  SunIcon,
  MoonIcon,
  BellIcon,
  ArrowRightIcon,
  RefreshCwIcon,
} from 'lucide-react'

interface PendingBatchNotif {
  assignment_id: number
  annotator_username: string
  project_name: string
  pending_review: number
  image_count: number
  status: string
  updated_at?: string | null
}

export function Topbar({ title, left, right }: { title: string; left?: ReactNode; right?: ReactNode }) {
  const { user, logout } = useAuth()
  const [theme, , toggleTheme] = useTheme()
  const [notifOpen, setNotifOpen] = useState(false)
  const [notifications, setNotifications] = useState<PendingBatchNotif[]>([])
  const [loadingNotif, setLoadingNotif] = useState(false)
  const prevNotifsRef = useRef<Map<number, { pending_review: number; updated_at?: string | null }>>(new Map())
  const notifInitRef = useRef(false)

  const canReview = Boolean(
    user && ['SUPER_ADMIN', 'ADMIN', 'MANAGER', 'DATA_ENGINEER', 'REVIEWER'].includes(user.role),
  )

  const fetchNotifications = async () => {
    if (!canReview) return
    setLoadingNotif(true)
    try {
      const assignments = await listAssignments()
      const list: PendingBatchNotif[] = []
      for (const a of assignments || []) {
        if (a.status === 'CANCELLED') continue
        const pend = a.pending_review_count ?? 0
        const isSubmitted = ['SUBMITTED_FOR_REVIEW', 'COMPLETION_REQUESTED'].includes(a.status)
        if (pend > 0 || isSubmitted) {
          list.push({
            assignment_id: a.id,
            annotator_username: a.assignee_username || `User #${a.annotator_id ?? ''}`,
            project_name: a.dataset_name || `Dataset #${a.dataset_id}`,
            pending_review: pend,
            image_count: a.allocated_count ?? a.target_file_count ?? 0,
            status: a.status,
            updated_at: a.updated_at ?? null,
          })
        }
      }
      list.sort((a, b) => b.assignment_id - a.assignment_id)
      if (notifInitRef.current) {
        for (const n of list) {
          const prev = prevNotifsRef.current.get(n.assignment_id)
          const isNewOrUpdated =
            !prev ||
            n.pending_review > prev.pending_review ||
            (n.updated_at && prev.updated_at && n.updated_at !== prev.updated_at)
          if (isNewOrUpdated) {
            toast.info(
              `${n.annotator_username} submitted ${n.pending_review > 0 ? `${n.pending_review} image(s) for review` : `Batch #${n.assignment_id}`} (${n.project_name})`,
            )
          }
        }
      }
      prevNotifsRef.current = new Map(
        list.map((n) => [n.assignment_id, { pending_review: n.pending_review, updated_at: n.updated_at }]),
      )
      notifInitRef.current = true
      setNotifications(list)
    } catch {
      // Ignore background polling errors
    } finally {
      setLoadingNotif(false)
    }
  }

  useEffect(() => {
    if (!canReview) return
    fetchNotifications()
    const timer = window.setInterval(fetchNotifications, 15000)
    return () => window.clearInterval(timer)
  }, [canReview])

  return (
    <header data-app-header className="flex min-h-14 min-w-0 flex-wrap items-center gap-x-4 gap-y-2 border-b border-line-subtlest bg-bg-surface px-[var(--page-gutter)] py-2">
      {left && (
        <div className="order-last flex min-w-0 max-w-full flex-wrap items-center gap-2 [&>div]:flex-wrap lg:order-first">
          {left}
        </div>
      )}
      <div className="flex min-w-0 flex-[1_1_7rem] items-center gap-2 sm:gap-3">
        <MobileNavigation />
        <h1 className="min-w-0 flex-1 truncate text-base font-semibold text-txt" title={title}>{title}</h1>
      </div>
      {right && (
        <div className="order-last flex min-w-0 max-w-full basis-full flex-wrap items-center gap-2 [&>div]:min-w-0 [&>div]:max-w-full [&>div]:flex-wrap xl:order-none xl:basis-auto">
          {right}
        </div>
      )}
      <div className="ml-auto flex shrink-0 items-center gap-1 sm:gap-2">
        <NasStatusPill />
        {canReview && (
          <Popover open={notifOpen} onOpenChange={(open) => {
            setNotifOpen(open)
            if (open) fetchNotifications()
          }}>
            <PopoverTrigger asChild>
              <Button
                variant="ghost"
                size="sm"
                title="Submission Notifications"
                aria-label="Submission Notifications"
                className="relative size-8 p-0 text-txt-subtle hover:text-txt"
              >
                <BellIcon className={`size-4 ${notifications.length > 0 ? 'text-amber-500' : ''}`} />
                {notifications.length > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
                    {notifications.length}
                  </span>
                )}
              </Button>
            </PopoverTrigger>
            <PopoverContent align="end" collisionPadding={12} className="w-80 rounded-lg bg-bg-surface p-0 shadow-xl">
              <div className="flex items-center justify-between border-b border-line-subtlest px-3 py-2.5">
                <div>
                  <p className="text-xs font-semibold text-txt">Submission Notifications</p>
                  <p className="text-[11px] text-txt-subtle">
                    {notifications.length > 0
                      ? `${notifications.length} batch(es) awaiting review`
                      : 'All caught up'}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={fetchNotifications}
                  disabled={loadingNotif}
                  className="size-7 p-0"
                  title="Refresh notifications"
                >
                  <RefreshCwIcon className={`size-3.5 ${loadingNotif ? 'animate-spin' : ''}`} />
                </Button>
              </div>

              <div className="max-h-72 overflow-y-auto divide-y divide-line-subtlest">
                {notifications.length === 0 ? (
                  <p className="px-3 py-6 text-center text-xs text-txt-subtle">
                    No submitted tasks waiting for review.
                  </p>
                ) : (
                  notifications.map((n) => (
                    <Link
                      key={n.assignment_id}
                      to={`/annotation/assignments/${n.assignment_id}`}
                      onClick={() => setNotifOpen(false)}
                      className="flex items-start justify-between gap-2 px-3 py-2.5 text-xs transition-colors hover:bg-muted/60"
                    >
                      <div className="min-w-0 space-y-0.5">
                        <p className="font-semibold text-txt truncate">
                          {n.annotator_username} submitted Batch #{n.assignment_id}
                        </p>
                        <p className="text-[11px] text-txt-subtle truncate">
                          {n.project_name} •{' '}
                          <span className="font-mono text-amber-500">
                            {n.pending_review > 0 ? `${n.pending_review} to review` : `${n.image_count} images`}
                          </span>
                        </p>
                      </div>
                      <span className="mt-0.5 inline-flex items-center gap-0.5 text-[11px] font-medium text-primary shrink-0">
                        Review <ArrowRightIcon className="size-3" />
                      </span>
                    </Link>
                  ))
                )}
              </div>
            </PopoverContent>
          </Popover>
        )}
        <Button
          variant="ghost"
          size="sm"
          onClick={toggleTheme}
          title={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
          aria-label={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
          className="size-7 p-0 text-txt-subtle hover:text-txt"
        >
          {theme === 'dark' ? <SunIcon className="size-3.5" /> : <MoonIcon className="size-3.5" />}
        </Button>
        {user ? (
          <div className="flex items-center gap-1 border-l border-line-subtlest pl-1 sm:gap-2 sm:pl-2">
            <div className="hidden min-w-0 items-center gap-1.5 text-xs text-txt md:flex">
              <UserIcon className="size-3.5 text-txt-subtler" />
              <span className="max-w-32 truncate font-medium" title={user.username}>{user.username}</span>
              <Badge variant="outline" className="text-[10px] py-0 px-1.5">
                {user.role}
              </Badge>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={logout}
              aria-label="Sign Out"
              title="Sign Out"
              className="size-7 p-0"
            >
              <LogOutIcon className="size-3.5" />
            </Button>
          </div>
        ) : (
          <Button asChild variant="outline" size="sm" className="border-l pl-3">
            <Link to="/login">
              <LogInIcon className="mr-1 size-3.5" /> Sign In
            </Link>
          </Button>
        )}
      </div>
    </header>
  )
}
