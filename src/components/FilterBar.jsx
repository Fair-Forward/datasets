import { useState } from 'react'
import MultiSelect from './MultiSelect'
import { EMPTY_FILTERS, typeOptions } from '../utils/filters'

const MATURITY_LABELS = {
  dataset: 'Datasets+',
  model: 'Models+',
  pilot: 'Pilots+',
  usecase: 'Use Cases+',
  business: 'Business Model'
}

const DEFAULT_VIEWS = [
  { value: 'all', label: 'All items' },
  { value: 'datasets', label: 'Datasets' },
  { value: 'usecases', label: 'Use cases' }
]

const FilterBar = ({ filters, onFilterChange, availableFilters }) => {
  const { sdgs = [], data_types = [], countries = [], maturity_stages = [], statuses = [] } = availableFilters || {}

  // Maturity / Status are secondary; keep them tucked away so the primary decision point
  // stays small. Open by default only when one is already applied (e.g. arriving via a
  // shared URL) so the active filter is never hidden.
  const advancedActiveCount = [filters.maturity, filters.status].filter(Boolean).length
  const [showMore, setShowMore] = useState(() => advancedActiveCount > 0)

  const setFilter = (patch) => onFilterChange({ ...filters, ...patch })

  const clearFilters = () => onFilterChange(EMPTY_FILTERS)

  const activeView = filters.view || 'all'
  const statusLabel = (value) => statuses.find(s => s.value === value)?.label || value

  const hasActiveFilters = filters.search || filters.sdg.length > 0 || filters.dataType.length > 0 ||
    filters.country.length > 0 || filters.maturity || filters.status || (filters.view && filters.view !== 'all')

  // Applied filters, surfaced as removable chips so what's active is recognizable
  // rather than something the user has to re-open each dropdown to recall.
  // One chip per chosen value; removing a chip removes only that value.
  const without = (key, value) => () => setFilter({ [key]: filters[key].filter(v => v !== value) })
  const activeChips = [
    ...filters.dataType.map(v => ({ key: `dataType:${v}`, label: `Type: ${v}`, clear: without('dataType', v) })),
    ...filters.sdg.map(v => ({ key: `sdg:${v}`, label: /^sdg/i.test(v) ? v : `SDG: ${v}`, clear: without('sdg', v) })),
    ...filters.country.map(v => ({ key: `country:${v}`, label: `Country: ${v}`, clear: without('country', v) }))
  ]
  if (filters.maturity) activeChips.push({ key: 'maturity', label: `Maturity: ${MATURITY_LABELS[filters.maturity] || filters.maturity}`, clear: () => setFilter({ maturity: '' }) })
  if (filters.status) activeChips.push({ key: 'status', label: `Status: ${statusLabel(filters.status)}`, clear: () => setFilter({ status: '' }) })

  return (
    <div className="filters">
      <div className="filters-content">
        <div className="filter-segmented" role="group" aria-label="Filter by item type">
          {DEFAULT_VIEWS.map((view) => (
            <button
              key={view.value}
              type="button"
              className={`segment${activeView === view.value ? ' active' : ''}`}
              onClick={() => setFilter({ view: view.value })}
              aria-pressed={activeView === view.value}
            >
              {view.label}
            </button>
          ))}
        </div>

        <div className="filter-chips">
          <MultiSelect
            name="type"
            label="Filter by data type"
            options={typeOptions(data_types)}
            selected={filters.dataType}
            onChange={(dataType) => setFilter({ dataType })}
          />

          <MultiSelect
            name="sdg"
            label="Filter by SDG"
            options={sdgs.map(value => ({ value }))}
            selected={filters.sdg}
            onChange={(sdg) => setFilter({ sdg })}
          />

          <MultiSelect
            name="country"
            label="Filter by country"
            options={countries.map(value => ({ value }))}
            selected={filters.country}
            onChange={(country) => setFilter({ country })}
          />

          <button
            type="button"
            className={`more-filters-btn${showMore ? ' open' : ''}`}
            onClick={() => setShowMore(v => !v)}
            aria-expanded={showMore}
            aria-controls="filters-drawer"
          >
            <i className="fas fa-sliders" aria-hidden="true"></i>
            More filters{advancedActiveCount > 0 ? ` (${advancedActiveCount})` : ''}
          </button>

          {hasActiveFilters && (
            <button className="clear-filters-btn" onClick={clearFilters}>
              <i className="fas fa-xmark" aria-hidden="true"></i>
              Clear
            </button>
          )}
        </div>
      </div>

      {showMore && (
        <div className="filters-drawer" id="filters-drawer">
          <div className="filters-drawer-inner">
            <select
              className="filter-chip"
              value={filters.maturity || ''}
              onChange={(e) => setFilter({ maturity: e.target.value })}
              aria-label="Filter by maturity stage"
            >
              <option value="">maturity: any</option>
              {maturity_stages.map(stage => (
                <option key={stage} value={stage}>
                  {MATURITY_LABELS[stage] || stage}
                </option>
              ))}
            </select>

            {statuses.length > 0 && (
              <select
                className="filter-chip"
                value={filters.status || ''}
                onChange={(e) => setFilter({ status: e.target.value })}
                aria-label="Filter by link status"
              >
                <option value="">status: any</option>
                {statuses.map(s => (
                  <option key={s.value} value={s.value}>{s.label}</option>
                ))}
              </select>
            )}
          </div>
        </div>
      )}

      {activeChips.length > 0 && (
        <div className="filters-active">
          <div className="filters-active-inner">
            {activeChips.map(chip => (
              <button
                key={chip.key}
                type="button"
                className="filter-active-chip"
                onClick={chip.clear}
                aria-label={`Remove filter ${chip.label}`}
              >
                {chip.label}
                <i className="fas fa-xmark" aria-hidden="true"></i>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default FilterBar
