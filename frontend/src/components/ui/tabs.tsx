import * as React from 'react'
import * as TabsPrimitive from '@radix-ui/react-tabs'

import { cn } from '@/lib/utils'

const Tabs = TabsPrimitive.Root

function TabsList({ className, ...props }: React.ComponentProps<typeof TabsPrimitive.List>) {
  return (
    <TabsPrimitive.List
      className={cn(
        'inline-flex h-auto min-h-9 w-fit max-w-full flex-wrap items-stretch justify-start rounded-lg bg-bg-sunken p-1 text-txt-subtler',
        className,
      )}
      {...props}
    />
  )
}

function TabsTrigger({ className, ...props }: React.ComponentProps<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      className={cn(
        "inline-flex min-w-0 flex-auto items-center justify-center gap-1.5 rounded-md px-2 py-1 text-center text-sm font-medium leading-tight break-words [&>svg]:shrink-0 transition-colors focus-visible:outline-none disabled:pointer-events-none disabled:bg-bg-disabled disabled:text-txt-disabled",
        'data-[state=active]:bg-bg-surface data-[state=active]:text-txt data-[state=active]:shadow-sm',
        className,
      )}
      {...props}
    />
  )
}

function TabsContent({ className, ...props }: React.ComponentProps<typeof TabsPrimitive.Content>) {
  return <TabsPrimitive.Content className={cn('min-w-0 max-w-full flex-1 outline-none', className)} {...props} />
}

export { Tabs, TabsList, TabsTrigger, TabsContent }
