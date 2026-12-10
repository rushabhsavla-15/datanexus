/** X-AnyLabeling rectangles can use opposite corners or list all four corners. */
export function rectangleBounds(points: readonly (readonly number[])[]) {
  if (points.length !== 2 && points.length !== 4) return null

  const xs = points.map(point => point[0])
  const ys = points.map(point => point[1])
  if (!xs.every(Number.isFinite) || !ys.every(Number.isFinite)) return null

  const x = Math.min(...xs)
  const y = Math.min(...ys)
  const width = Math.max(...xs) - x
  const height = Math.max(...ys) - y
  return width > 0 && height > 0 ? { x, y, width, height } : null
}
