import * as React from 'react'

import { cn } from '@/lib/utils'

function TableScroll({ className, ...props }: React.ComponentProps<'div'>) {
  return (
    <div
      data-table-scroll
      role="region"
      aria-label="Scrollable table"
      tabIndex={0}
      className={cn('relative w-full min-w-0 max-w-full overflow-x-auto overscroll-x-contain focus-visible:outline-2 focus-visible:outline-offset-[-2px]', className)}
      {...props}
    />
  )
}

function Table({ className, ...props }: React.ComponentProps<'table'>) {
  return (
    <TableScroll>
      <table className={cn('w-full caption-bottom text-sm', className)} {...props} />
    </TableScroll>
  )
}

function TableHeader({ className, ...props }: React.ComponentProps<'thead'>) {
  return <thead className={cn('[&_tr]:border-b', className)} {...props} />
}

function TableBody({ className, ...props }: React.ComponentProps<'tbody'>) {
  return <tbody className={cn('[&_tr:last-child]:border-0', className)} {...props} />
}

function TableRow({ className, ...props }: React.ComponentProps<'tr'>) {
  return (
    <tr
      className={cn('border-b border-line-subtlest bg-bg-surface transition-colors hover:bg-bg-grey-100 data-[state=selected]:bg-primary-lightest', className)}
      {...props}
    />
  )
}

function TableHead({ className, ...props }: React.ComponentProps<'th'>) {
  return (
    <th
      className={cn(
        'h-10 bg-bg-sunken px-2 text-left align-middle font-medium text-txt-subtler whitespace-nowrap',
        className,
      )}
      {...props}
    />
  )
}

function TableCell({ className, ...props }: React.ComponentProps<'td'>) {
  return <td className={cn('p-2 align-middle text-txt-subtle whitespace-nowrap', className)} {...props} />
}

export { TableScroll, Table, TableHeader, TableBody, TableRow, TableHead, TableCell }
