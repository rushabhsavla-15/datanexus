import { describe, expect, it } from 'vitest'

import { rectangleBounds } from './annotationGeometry'

describe('rectangleBounds', () => {
  it('draws the four-corner Cat annotation whose first two points share the top edge', () => {
    const bounds = rectangleBounds([[98.61, 32.07], [482.37, 32.07], [482.37, 361.41], [98.61, 361.41]])
    expect(bounds).toMatchObject({ x: 98.61, y: 32.07 })
    expect(bounds?.width).toBeCloseTo(383.76)
    expect(bounds?.height).toBeCloseTo(329.34)
  })

  it('supports reversed opposite corners', () => {
    expect(rectangleBounds([[20, 25], [5, 10]])).toEqual({ x: 5, y: 10, width: 15, height: 15 })
  })

  it('skips degenerate or invalid shapes', () => {
    expect(rectangleBounds([[5, 10], [20, 10]])).toBeNull()
    expect(rectangleBounds([[5, 10], [20, NaN]])).toBeNull()
  })
})
