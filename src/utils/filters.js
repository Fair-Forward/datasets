// The catalog's filters as kept in the address. Type, SDG and country take several values: a project
// matches when it has any of the chosen values in a filter (OR), and every filter in use (AND).
import { IMAGERY_TYPES } from './dataTypes.js'

export const EMPTY_FILTERS = Object.freeze({
  search: '', view: 'all', sdg: Object.freeze([]), dataType: Object.freeze([]), country: Object.freeze([]),
  maturity: '', status: ''
})

const unique = (values) => [...new Set(values.filter(Boolean))]

export const parseFilters = (params) => ({
  search: params.get('search') || '',
  view: params.get('view') || 'all',
  sdg: unique(params.getAll('sdg')),
  dataType: unique(params.getAll('dataType')),
  // 'region' is the name the address and the Insights links use; 'country' is read as well.
  country: unique([...params.getAll('country'), ...params.getAll('region')]),
  maturity: params.get('maturity') || '',
  status: params.get('status') || ''
})

export const filtersToParams = (filters) => {
  const params = new URLSearchParams()
  if (filters.search) params.set('search', filters.search)
  if (filters.view && filters.view !== 'all') params.set('view', filters.view)
  filters.sdg.forEach(v => params.append('sdg', v))
  filters.dataType.forEach(v => params.append('dataType', v))
  filters.country.forEach(v => params.append('region', v))
  if (filters.maturity) params.set('maturity', filters.maturity)
  if (filters.status) params.set('status', filters.status)
  return params
}

// Drops values the catalog no longer offers (a shared link from before a tag was renamed), so a stale
// value never empties the catalog.
export const withKnownValues = (filters, { sdgs = [], data_types = [], countries = [] }) => ({
  ...filters,
  sdg: filters.sdg.filter(v => sdgs.includes(v)),
  dataType: filters.dataType.filter(v => data_types.includes(v)),
  country: filters.country.filter(v => countries.includes(v))
})

const anyOf = (chosen, values = []) => chosen.length === 0 || chosen.some(v => values.includes(v))

export const matchesFacets = (project, filters) =>
  anyOf(filters.sdg, project.sdgs) &&
  anyOf(filters.dataType, project.data_types) &&
  anyOf(filters.country, project.countries) &&
  (!filters.maturity || (project.maturity_tags || []).includes(filters.maturity))

// The type filter's options: Geospatial first with the imagery tags indented under it, then the rest
// alphabetically. Without Geospatial in the catalog the imagery tags simply join the alphabetical run.
export const typeOptions = (dataTypes) => {
  if (!dataTypes.includes('Geospatial')) return [...dataTypes].sort().map(value => ({ value, depth: 0 }))
  const imagery = IMAGERY_TYPES.filter(t => dataTypes.includes(t))
  const rest = dataTypes.filter(t => t !== 'Geospatial' && !imagery.includes(t)).sort()
  return [
    { value: 'Geospatial', depth: 0 },
    ...imagery.map(value => ({ value, depth: 1 })),
    ...rest.map(value => ({ value, depth: 0 }))
  ]
}
