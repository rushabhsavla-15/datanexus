import { useEffect, useState } from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboardIcon,
  FolderKanbanIcon,
  UsersIcon,
  ActivityIcon,
  BarChart3Icon,
  SettingsIcon,
  PlusIcon,
  LogOutIcon,
  LayersIcon,
  MenuIcon,
  XIcon,
} from 'lucide-react'

import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { useAuth } from '@/lib/auth'

export function Sidebar({ className, onNavigate }: { className?: string; onNavigate?: () => void }) {
  const { user, logout, hasRole } = useAuth()

  const canCreateProject = !user || hasRole(['DATA_ENGINEER', 'SUPER_ADMIN', 'ADMIN'])

  const navItems = [
    {
      label: 'Dashboard',
      to: '/',
      icon: LayoutDashboardIcon,
      end: true,
    },
    {
      label: 'Projects',
      to: '/projects',
      icon: FolderKanbanIcon,
      end: false,
    },
    {
      label: 'Team',
      to: '/team',
      icon: UsersIcon,
      end: false,
    },
    {
      label: 'Activity',
      to: '/activity',
      icon: ActivityIcon,
      end: false,
    },
    {
      label: 'Reports & Analytics',
      to: '/reports',
      icon: BarChart3Icon,
      end: false,
    },
    {
      label: 'Settings',
      to: '/settings',
      icon: SettingsIcon,
      end: false,
    },
  ]

  return (
    <aside className={cn("flex h-full min-h-0 min-w-0 flex-col justify-between gap-4 overflow-y-auto overscroll-contain border-r border-line-subtlest bg-bg-sunken px-3 py-4", className)}>
      <div className="space-y-4">
        {/* Brand Header */}
        <div className="px-2 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex size-8 items-center justify-center rounded-lg bg-primary text-txt-button-invert shadow-sm">
              <LayersIcon className="size-4" />
            </div>
            <div>
              <span className="font-extrabold text-base tracking-tight text-txt block leading-tight">
                DataNexus
              </span>
              <span className="text-[10px] text-txt-subtler font-medium block leading-tight">
                AI Data Platform
              </span>
            </div>
          </div>
          <span className="text-[10px] bg-primary-lightest text-primary-text px-1.5 py-0.5 rounded font-mono font-bold">
            v1.0
          </span>
        </div>

        {/* Primary Action Button */}
        {canCreateProject && (
          <Button asChild size="sm" className="w-full justify-start gap-2 shadow-sm font-semibold">
            <NavLink to="/projects/new" onClick={onNavigate}>
              <PlusIcon className="size-4" /> New Project
            </NavLink>
          </Button>
        )}

        {/* Consolidated Navigation */}
        <nav aria-label="Main navigation" className="flex flex-col gap-1 pt-1">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={onNavigate}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-txt-subtler transition-all hover:bg-bg-surface hover:text-txt',
                    isActive && 'bg-primary-lightest text-primary-text border border-line-primary font-semibold'
                  )
                }
              >
                <Icon className="size-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </nav>
      </div>

      {/* Footer Profile & Logout */}
      <div className="border-t border-line-subtlest pt-3 space-y-2">
        {user ? (
          <div className="rounded-md bg-bg-surface border border-line-subtlest p-2.5 flex items-center justify-between">
            <div className="overflow-hidden">
              <p className="text-xs font-semibold text-txt truncate">{user.username}</p>
              <Badge variant="outline" className="text-[9px] px-1 py-0 font-mono mt-0.5">
                {user.role}
              </Badge>
            </div>
            <Button
              variant="ghost"
              size="icon"
              className="size-7 text-txt-subtler hover:text-red-text"
              onClick={logout}
              aria-label="Sign Out"
              title="Sign Out"
            >
              <LogOutIcon className="size-3.5" />
            </Button>
          </div>
        ) : (
          <div className="text-[11px] text-txt-subtler px-2 flex items-center justify-between">
            <span>System Active</span>
            <span className="size-2 rounded-full bg-green animate-pulse" />
          </div>
        )}
      </div>
    </aside>
  )
}

export function MobileNavigation() {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 64rem)')
    const closeOnDesktop = () => {
      if (desktop.matches) setOpen(false)
    }
    desktop.addEventListener('change', closeOnDesktop)
    return () => desktop.removeEventListener('change', closeOnDesktop)
  }, [])

  return (
    <DialogPrimitive.Root open={open} onOpenChange={setOpen}>
      <DialogPrimitive.Trigger asChild>
        <Button variant="ghost" size="icon" className="size-8 shrink-0 lg:hidden" aria-label="Open navigation">
          <MenuIcon />
        </Button>
      </DialogPrimitive.Trigger>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-backdrop lg:hidden" />
        <DialogPrimitive.Content className="fixed inset-y-0 left-0 z-50 h-dvh w-[min(18rem,calc(100%-1.5rem))] bg-bg-sunken shadow-xl lg:hidden">
          <DialogPrimitive.Title className="sr-only">Main navigation</DialogPrimitive.Title>
          <DialogPrimitive.Description className="sr-only">Browse DataNexus pages</DialogPrimitive.Description>
          <DialogPrimitive.Close asChild>
            <Button variant="ghost" size="icon" className="absolute right-3 top-3 z-10 size-8" aria-label="Close navigation">
              <XIcon />
            </Button>
          </DialogPrimitive.Close>
          <Sidebar className="pt-12" onNavigate={() => setOpen(false)} />
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  )
}
