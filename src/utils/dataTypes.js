// Data-type tags that name where a project's pictures come from. Each sits under Geospatial in the
// type filter, and leads a card's type label, since it says more than the broad tag beside it.
export const IMAGERY_TYPES = ['Satellite Imagery', 'Drone Imagery']

// "First tag +N more", with an imagery tag first; the stored order is left as it is.
export const cardTypeLabel = (dataTypes = []) => {
  if (dataTypes.length === 0) return null
  const imagery = dataTypes.filter(t => IMAGERY_TYPES.includes(t))
  const ordered = [...imagery, ...dataTypes.filter(t => !IMAGERY_TYPES.includes(t))]
  return ordered.length > 1 ? `${ordered[0]} +${ordered.length - 1}` : ordered[0]
}
