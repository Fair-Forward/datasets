import { useState, useEffect, useMemo, useCallback, useRef } from 'react'
import { useSearchParams, useParams, useNavigate } from 'react-router-dom'
import CatalogHeader from '../components/CatalogHeader'
import FilterBar from '../components/FilterBar'
import ProjectCard from '../components/ProjectCard'
import DetailPanel from '../components/DetailPanel'
import Header from '../components/Header'
import Footer from '../components/Footer'
import { withBasePath } from '../utils/basePath'
import { rankScore } from '../utils/ranking'
import { buildSearchIndex, searchProjects } from '../utils/search'
import { EMPTY_FILTERS, filtersToParams, matchesFacets, parseFilters, withKnownValues } from '../utils/filters'
import { matchesStatus, entryStatusValues, STATUS_OPTIONS } from '../utils/health'

// The first row of prints can sit in the first screen, so they load straight away;
// the rest wait until they near the viewport.
const EAGER_PRINTS = 4

// Results follow every keystroke, but the address is written once typing pauses, so a search is
// recorded once rather than as "s", "sa", "sat", ... (the analytics counts every address change).
const SEARCH_URL_DELAY_MS = 1000

const count = (n, one, many) => `${n.toLocaleString('en')} ${n === 1 ? one : many}`

const prefersReducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

// Stands in for the page while catalog.json loads: the same shapes the page will
// have, so nothing jumps when it arrives.
const CatalogSkeleton = () => (
  <div className="catalog-skeleton" aria-busy="true">
    <p className="sr-only" role="status">Loading catalog...</p>
    <div className="skeleton-hero" aria-hidden="true">
      <span className="skeleton-line skeleton-h1" />
      <span className="skeleton-line skeleton-h1 short" />
      <span className="skeleton-line skeleton-lead" />
      <span className="skeleton-line skeleton-search" />
    </div>
    <div className="container">
      <div className="grid" aria-hidden="true">
        {Array.from({ length: 6 }, (_, i) => (
          <div className="skeleton-card" key={i}>
            <span className="skeleton-cover" />
            <span className="skeleton-line" />
            <span className="skeleton-line skeleton-title" />
            <span className="skeleton-line short" />
          </div>
        ))}
      </div>
    </div>
  </div>
)

const CatalogPage = () => {
  const [searchParams, setSearchParams] = useSearchParams()
  const routeParams = useParams()
  const navigate = useNavigate()
  const [catalogData, setCatalogData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selectedProject, setSelectedProjectState] = useState(null)
  // The open project, readable from callbacks in the same tick it changes (state is not yet).
  const selectedProjectRef = useRef(null)
  const setSelectedProject = useCallback((project) => {
    selectedProjectRef.current = project
    setSelectedProjectState(project)
  }, [])
  const resultsCountRef = useRef(null)
  const searchTimerRef = useRef(null)
  const lastWrittenRef = useRef(null)

  // Every address change the page makes itself goes through here, so the effect that reads
  // filters back from the address can tell those apart from back/forward navigation.
  const writeParams = useCallback((params) => {
    lastWrittenRef.current = params.toString()
    setSearchParams(params, { replace: true })
  }, [setSearchParams])

  // The address for a set of filters, keeping the open project's, so a filter change (or dropping a
  // stale value from a shared link) never takes the project out of the address while it is open.
  const filterParams = useCallback((f) => {
    const params = filtersToParams(f)
    const open = selectedProjectRef.current
    if (open) params.set('project', open.slug || open.id)
    return params
  }, [])

  // Cancels a search address still waiting for typing to pause; true when one was waiting.
  const cancelPendingSearch = useCallback(() => {
    if (!searchTimerRef.current) return false
    clearTimeout(searchTimerRef.current)
    searchTimerRef.current = null
    return true
  }, [])

  // The hero's Search button: filtering is already live, so submitting takes the
  // reader to the results and hands focus to the count, which then announces them.
  const handleBrowse = useCallback(() => {
    document.getElementById('main-content')?.scrollIntoView({
      behavior: prefersReducedMotion() ? 'auto' : 'smooth',
      block: 'start'
    })
    resultsCountRef.current?.focus({ preventScroll: true })
  }, [])

  // Handle project selection and URL updates
  const handleProjectSelect = useCallback((project) => {
    setSelectedProject(project)
    if (project) {
      // A search typed a moment ago is not in the address yet: write it with the project. The
      // address is read live, not from this render: the link flush below may have just written it.
      const params = cancelPendingSearch() ? filtersToParams(filtersRef.current) : new URLSearchParams(window.location.search)
      params.set('project', project.slug || project.id)
      writeParams(params)
    }
  }, [writeParams, cancelPendingSearch, setSelectedProject])

  const handleProjectClose = useCallback(() => {
    setSelectedProject(null)
    const params = cancelPendingSearch() ? filtersToParams(filtersRef.current) : new URLSearchParams(window.location.search)
    params.delete('project')
    writeParams(params)
  }, [writeParams, cancelPendingSearch, setSelectedProject])

  // Initialize filters from URL params (type, SDG and country may repeat; 'region' or 'country')
  const getInitialFilters = useCallback(() => parseFilters(searchParams), [searchParams])

  const [filters, setFilters] = useState(getInitialFilters)
  const filtersRef = useRef(filters)

  // Update filters when the address changes from outside (back/forward, a followed link); the
  // page's own writes are skipped, so a keystroke made meanwhile is never overwritten.
  useEffect(() => {
    if (searchParams.toString() === lastWrittenRef.current) return
    // An outside change: the page's last own write no longer describes the address, so a later
    // Back to that same address must be read again.
    lastWrittenRef.current = null
    cancelPendingSearch()
    const next = getInitialFilters()
    filtersRef.current = next
    setFilters(next)
  }, [searchParams, getInitialFilters, cancelPendingSearch])

  useEffect(() => () => clearTimeout(searchTimerRef.current), [])

  // A link followed while a search still waits for typing to pause (the header's Insights link)
  // would leave this page before the search reached its address, and Back would return without it.
  // The capture phase runs before the router's own click handler moves to the next page.
  useEffect(() => {
    const flushOnLink = (event) => {
      if (searchTimerRef.current && event.target.closest?.('a[href]') && cancelPendingSearch()) {
        writeParams(filterParams(filtersRef.current))
      }
    }
    document.addEventListener('click', flushOnLink, true)
    return () => document.removeEventListener('click', flushOnLink, true)
  }, [cancelPendingSearch, writeParams, filterParams])

  // Filters apply at once; the address follows at once, or after a pause while typing a search.
  const handleFilterChange = useCallback((newFilters) => {
    const previous = filtersRef.current
    filtersRef.current = newFilters
    setFilters(newFilters)
    cancelPendingSearch()
    const onlySearchChanged = newFilters.search !== previous.search &&
      Object.keys(newFilters).every(k => k === 'search' || newFilters[k] === previous[k])
    if (onlySearchChanged) {
      searchTimerRef.current = setTimeout(() => {
        searchTimerRef.current = null
        writeParams(filterParams(filtersRef.current))
      }, SEARCH_URL_DELAY_MS)
    } else {
      writeParams(filterParams(newFilters))
    }
  }, [writeParams, cancelPendingSearch, filterParams])

  // A shared link may name a tag, SDG or country the catalog no longer offers (a renamed tag). Such
  // values are dropped from the filters and the address, so they never show as an active filter.
  useEffect(() => {
    if (!catalogData) return
    const known = withKnownValues(filters, catalogData.filters || {})
    if (['sdg', 'dataType', 'country'].some(k => known[k].length !== filters[k].length)) {
      handleFilterChange(known)
    }
  }, [catalogData, filters, handleFilterChange])

  const loadCatalog = useCallback(() => {
    setLoading(true)
    setError(null)
    // health.json is enriched separately (weekly) and merged here by id. A missing or
    // failed fetch must never break the catalog -- the signal is purely additive.
    const healthPromise = fetch(withBasePath('data/health.json'))
      .then(res => (res.ok ? res.json() : null))
      .catch(() => null)
    Promise.all([
      fetch(withBasePath('data/catalog.json')).then(res => {
        if (!res.ok) throw new Error('Failed to load catalog data')
        return res.json()
      }),
      healthPromise
    ])
      .then(([data, health]) => {
        if (health?.entries && Array.isArray(data.projects)) {
          data.projects = data.projects.map(p => ({ ...p, health: health.entries[p.id] || null }))
        }
        setCatalogData(data)
        setLoading(false)
        
        // Open a project from either the ?project= query or the /projects/:slug path
        // (the prerendered SEO pages boot at the path form).
        const fromPath = routeParams.slug
        const projectParam = searchParams.get('project') || fromPath
        if (projectParam && data.projects) {
          let project = null

          // Try 1: extract ui_X prefix (handles new slugs and plain IDs)
          // Pattern matches the stable Project ID format from the Google Sheet
          const match = projectParam.match(/^(ui_\d+)/)
          if (match) {
            project = data.projects.find(p => p.id === match[1])
          }

          // Try 2: alias map (handles old title-based URLs)
          if (!project && data.aliases?.[projectParam]) {
            project = data.projects.find(p => p.id === data.aliases[projectParam])
          }

          if (project) {
            setSelectedProject(project)
            const canonicalSlug = project.slug || project.id
            if (fromPath) {
              // Entered via the prerendered /projects/<slug>/ page. Hand off to the
              // app's single in-app URL form (?project=) so everything a person sees or
              // shares uses one shape -- the same one as older shared/report links.
              // Search engines still index the /projects/<slug>/ page itself (its static
              // <link rel="canonical"> points there); this is only the post-load handoff.
              navigate(`/?project=${canonicalSlug}`, { replace: true })
            } else if (projectParam !== canonicalSlug) {
              // Entered via ?project= -- rewrite to the canonical slug as before.
              const params = new URLSearchParams(searchParams)
              params.set('project', canonicalSlug)
              writeParams(params)
            }
          }
        }
      })
      .catch(err => {
        console.error('Error loading catalog:', err)
        setError(err.message)
        setLoading(false)
      })
  }, [])

  // Load catalog data
  useEffect(() => { loadCatalog() }, [])

  // Status filter options, derived from the merged (weekly) health data. Only statuses actually
  // present are offered; if health.json failed to load there are none and the filter stays hidden.
  const availableStatuses = useMemo(() => {
    if (!catalogData?.projects) return []
    const present = new Set()
    catalogData.projects.forEach(p => entryStatusValues(p.health).forEach(v => present.add(v)))
    return STATUS_OPTIONS.filter(o => present.has(o.value))
  }, [catalogData])

  // Built once per catalog; searching it is then a lookup per keystroke.
  const searchIndex = useMemo(
    () => buildSearchIndex(catalogData?.projects || []),
    [catalogData]
  )

  // Project id -> match score, or null when there is no search to apply.
  const searchScores = useMemo(
    () => (filters.search ? searchProjects(searchIndex, filters.search) : null),
    [searchIndex, filters.search]
  )

  // Filter projects
  const filteredProjects = useMemo(() => {
    if (!catalogData?.projects) return []

    let projects = catalogData.projects

    // Search: every word typed, in any order, across the project's text fields.
    if (searchScores) {
      projects = projects.filter(p => searchScores.has(p.id))
    }

    // Type, SDG and country (any chosen value within each, all filters in use) and maturity.
    // Values the catalog no longer offers (an old shared link) are ignored rather than matching nothing.
    const facets = withKnownValues(filters, catalogData.filters || {})
    projects = projects.filter(p => matchesFacets(p, facets))

    // Status filter (availability + activity). Only applied when the value is actually available,
    // so a stale/bookmarked ?status= with no health data loaded does not silently empty the catalog.
    if (filters.status && availableStatuses.some(o => o.value === filters.status)) {
      projects = projects.filter(p => matchesStatus(p.health, filters.status))
    }

    // View filter: datasets / use cases, or a maturity stage deep-linked from the
    // Insights Sankey. Unknown views (e.g. a stale ?view=lacuna bookmark) match no
    // stage here, so they fall through and leave the full catalog rather than
    // emptying it.
    if (filters.view === 'datasets') {
      projects = projects.filter(p => p.has_dataset)
    } else if (filters.view === 'usecases') {
      projects = projects.filter(p => p.has_usecase)
    } else if (filters.view && filters.view !== 'all') {
      const maturityStages = catalogData.filters?.maturity_stages || []
      if (maturityStages.includes(filters.view)) {
        projects = projects.filter(p => p.maturity_tags && p.maturity_tags.includes(filters.view))
      }
    }

    // Best match first while searching; otherwise (and between equal matches) the combined rank:
    // documentation depth, boosted by recent activity and link availability.
    // Copy first so we never sort catalogData.projects (state) in place.
    return [...projects].sort((a, b) =>
      (searchScores ? searchScores.get(b.id) - searchScores.get(a.id) : 0) || rankScore(b) - rankScore(a))
  }, [catalogData, filters, availableStatuses, searchScores])

  // Calculate dynamic stats based on filtered results
  const dynamicStats = useMemo(() => {
    if (!catalogData?.stats) return null
    const countryCodes = catalogData.filters?.country_codes || {}
    
    // Count datasets and usecases from filtered projects
    let datasetCount = 0
    let usecaseCount = 0
    let accessNoteCount = 0
    filteredProjects.forEach(p => {
      if (p.dataset_links) datasetCount += p.dataset_links.length
      if (p.usecase_links) usecaseCount += p.usecase_links.length
      if (p.has_access_note) accessNoteCount += 1
    })
    
    return {
      total_projects: filteredProjects.length,
      total_datasets: datasetCount,
      total_usecases: usecaseCount,
      total_access_note_projects: accessNoteCount,
      // Countries by ISO code, the rule behind the header's total: regional and global
      // scopes ("East Africa", "Global") have no code, and two spellings of one country
      // share one.
      total_countries: new Set(
        filteredProjects.flatMap(p => p.countries || []).map(c => countryCodes[c]).filter(Boolean)
      ).size
    }
  }, [filteredProjects, catalogData])

  const clearAllFilters = useCallback(() => {
    handleFilterChange(EMPTY_FILTERS)
  }, [handleFilterChange])

  // Handle escape key to close panel
  useEffect(() => {
    const handleEsc = (e) => {
      if (e.key === 'Escape' && selectedProject) {
        handleProjectClose()
      }
    }
    window.addEventListener('keydown', handleEsc)
    return () => window.removeEventListener('keydown', handleEsc)
  }, [selectedProject, handleProjectClose])

  if (loading) {
    return (
      <div>
        <Header />
        <main>
          <CatalogSkeleton />
        </main>
      </div>
    )
  }

  if (error || !catalogData) {
    return (
      <div>
        <Header />
        <main>
          <div className="container">
            <div className="catalog-error">
              <i className="fas fa-exclamation-triangle"></i>
              <p>We could not load the catalog right now.</p>
              <button className="retry-btn" onClick={loadCatalog}>
                <i className="fas fa-rotate-right"></i> Try again
              </button>
              <p className="catalog-error-detail">
                If the problem persists, please{' '}
                <a href="https://github.com/Fair-Forward/datasets/issues" target="_blank" rel="noopener noreferrer">
                  report it on GitHub
                </a>.
              </p>
            </div>
          </div>
        </main>
      </div>
    )
  }

  return (
    <div>
      <CatalogHeader
        totals={catalogData.stats}
        search={filters.search}
        onSearchChange={(value) => handleFilterChange({ ...filters, search: value })}
        onBrowse={handleBrowse}
      />

      <main id="main-content">
      <FilterBar 
        filters={filters} 
        onFilterChange={handleFilterChange}
        availableFilters={{
          ...catalogData.filters,
          statuses: availableStatuses
        }}
      />
      
      <div className="container">
        <h2 className="sr-only">Project catalog</h2>
        <div className="results-bar">
          <div className="results-summary">
            {/* The live count for the current filter (the hero states the whole
                catalogue). Focus lands here from the hero's Search button. */}
            <p className="results-count" ref={resultsCountRef} tabIndex={-1} aria-live="polite">
              {filteredProjects.length === catalogData.stats.total_projects
                ? count(filteredProjects.length, 'project', 'projects')
                : `${filteredProjects.length.toLocaleString('en')} of ${count(catalogData.stats.total_projects, 'project', 'projects')}`}
            </p>
            {/* The breakdown only once a filter narrows the catalogue; unfiltered, it
                would repeat the totals in the header. */}
            {dynamicStats && filteredProjects.length > 0 && (
              <p className="results-detail">
                {filteredProjects.length < catalogData.stats.total_projects && (
                  <>
                    {count(dynamicStats.total_datasets, 'dataset', 'datasets')}
                    {' · '}{count(dynamicStats.total_usecases, 'pilot or use case', 'pilots and use cases')}
                    {' · '}{count(dynamicStats.total_countries, 'country', 'countries')}
                    {' · '}
                  </>
                )}
                {searchScores ? 'sorted by best match' : 'sorted by documentation depth and recent activity'}
              </p>
            )}
          </div>
          <div className="completeness-legend">
            <span className="completeness-legend-dots" aria-hidden="true">
              {[1,2,3,4,5].map(i => <span key={i} className={`completeness-dot${i <= 4 ? ' filled' : ''}`} />)}
            </span>
            <span>= documentation depth</span>
          </div>
        </div>
        <div className="grid" id="dataGrid">
          {filteredProjects.map((project, idx) => (
            <ProjectCard
              key={project.id || idx}
              project={project}
              onClick={handleProjectSelect}
              onFilterSDG={(sdg) => handleFilterChange({ ...filters, sdg: [sdg] })}
              eager={idx < EAGER_PRINTS}
            />
          ))}
        </div>
        
        {filteredProjects.length === 0 && (
          <div className="empty-state visible">
            <h3>No matching items found</h3>
            <p>Try adjusting your filters or search term to find what you're looking for.</p>
            <button type="button" className="link-quiet empty-state-action" onClick={clearAllFilters}>
              Clear filters and search
            </button>
          </div>
        )}
      </div>

      </main>

      {selectedProject && (
        <DetailPanel
          project={selectedProject}
          onClose={handleProjectClose}
        />
      )}

      <Footer />
    </div>
  )
}

export default CatalogPage
