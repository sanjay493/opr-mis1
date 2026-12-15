// Grouped manual-entry pages: each group is one route with a tab per entry
// form. A tab's `id` is the form's old route slug — /data-entry/<id> still
// exists and redirects to `${group.route}?tab=<id>` (see tabHref), so old
// links and bookmarks keep working. The forms themselves live in
// components/entry/<id>/Form.js (loaded by EntryTabs).
//
// Plain data module (no 'use client') so the server-side redirect pages can
// import it too.

export const ENTRY_GROUPS = [
  {
    id: 'production-techno',
    route: '/data-entry/production-techno',
    title: 'Production Entry',
    description: 'Production actuals, one month or a month range.',
    icon: '📊',
    tabs: [
      { id: 'production', label: 'Production Data Entry', description: 'Enter actual production values for each item; plan values come from the uploaded ABP.' },
      { id: 'production-range', label: 'Production — Month Range', description: 'Enter or correct one plant/unit\'s production across several months at once.' },
    ],
  },
  {
    id: 'techno-entry',
    route: '/data-entry/techno-entry',
    title: 'Techno & Key Parameters Entry',
    description: 'Techno-economic parameters and corrections, large BFs, key parameters, CO2 / water / PM and BF benchmarking.',
    icon: '⚙️',
    tabs: [
      { id: 'techno-manual', label: 'Techno Manual Entry', description: 'Enter techno-economic parameters manually for each plant and unit.' },
      { id: 'techno-correction', label: 'Techno Data Correction', description: 'Find one techno parameter across a month range and correct it inline.' },
      { id: 'bf-large-snapshot', label: 'SAIL Large BFs', description: 'Month and Till Month figures for BSP BF-8, RSP BF-5 and ISP BF-5.' },
      { id: 'key-parameters-manual', label: 'Key Parameters', description: 'CAPEX, Labour Productivity, Rake Detention, Demurrage, HM to PCM/Sand/Dry Pit, RLTIFR, Sinter Fe.' },
      { id: 'co2-water-pm-manual', label: 'CO2 / Water / PM', description: 'Enter CO2, water and PM figures when no EPI report is available, or correct a value.' },
      { id: 'bf-benchmark', label: 'Large BF Benchmarking', description: 'Non-SAIL large BFs and their per-FY figures, plus SAIL BF working volume.' },
    ],
  },
  {
    id: 'mines',
    route: '/data-entry/mines',
    title: 'Mines Entry',
    description: 'SAIL mines (coal, washery, flux), iron ore mines production & despatch, and mining leases.',
    icon: '⛏️',
    tabs: [
      { id: 'sail-mines', label: 'SAIL Mines (Page 4.5)', description: 'Monthly actual and plan for coal mines, washery, coal despatch and flux.' },
      { id: 'mines-production-despatch', label: 'Iron Ore Mines Production & Despatch', description: 'Mine-level fresh production and despatch by rail/road to captive, sales or pellet conversion.' },
      { id: 'mines-sales-booking', label: 'Sale Booking & Despatch (FY)', description: 'Iron ore sales to 3rd party for a whole FY: Plan (booking = despatch), actual booking and actual sale despatch by Rail / Road, month-wise.' },
      { id: 'mining-leases', label: 'Mining Leases (Annexure-1)', description: 'SAIL mining leases table: one row per lease, with merged mine / state / mineral / reserves / status cells.' },
    ],
  },
  {
    id: 'special-steel-entry',
    route: '/data-entry/special-steel-entry',
    title: 'Special Steel Entry',
    description: 'Value added products entry (ISP), grade clubbing, and the FY grade-wise order / despatch view.',
    icon: '🔩',
    tabs: [
      { id: 'special-steel', label: 'Value Added Products', description: 'ISP entry and corrections — other plants are auto-extracted from uploads.' },
      { id: 'special-steel-grade-clubs', label: 'Grade Clubbing - Value Added Products', description: 'Combine near-duplicate quality grades into one report row.' },
      { id: 'special-steel-fy-report', label: 'Order / Despatch — FY Grade-wise', description: 'One plant\'s order or despatch, grade-wise for every month of an FY, as stored; editors can correct figures inline.' },
    ],
  },
  {
    id: 'commentary',
    route: '/data-entry/commentary',
    title: 'Directorate Commercials Input',
    description: 'Commercial\'s highlights, price movement and India macro-economic indicators.',
    icon: '📝',
    tabs: [
      { id: 'steel-sales-highlights', label: 'Commercial\'s Highlights', description: 'Month and YTD Key Performance Parameter bullets for Steel Sales Performance.' },
      { id: 'market-intel', label: 'Price Movement & India Macro Economic Indicators', description: 'BigMint price series and India macro-economic figures, one month at a time.' },
    ],
  },
  {
    id: 'rail-report',
    route: '/data-entry/rail-report',
    title: 'Rail Production & Despatch Entry',
    description: 'Rail Production & Dispatch from BSP (page 18.5), by month or by item.',
    icon: '🛤️',
    tabs: [
      { id: 'rail-report', label: 'By Month', description: 'All items of one month, plus the footer remarks.' },
      { id: 'rail-report-item', label: 'By Item (Month Range)', description: 'One item across a from-to range of months.' },
    ],
  },
  {
    id: 'rail-logistics',
    route: '/data-entry/rail-logistics',
    title: 'Rail Logistics Entry',
    description: 'Monthly rail loading, iron ore rakes from mines and steel rake despatch from plants.',
    icon: '🚆',
    tabs: [
      { id: 'rail-loading', label: 'Monthly Rail Loading (Page 40.05)', description: 'Rakes loaded in the month by commodity: iron ore by mines group, flux by mine, ports, coal, plant despatch and export.' },
      { id: 'iron-ore-rakes', label: 'Iron Ore Rakes from Mines (Page 40.07)', description: 'Iron ore rakes loaded at each mine by wagon type (total rakes), for months the mines rake file does not cover.' },
      { id: 'rake-despatch', label: 'Steel Rake Despatch from Plants (Pages 40.1-40.3)', description: 'Plan rakes/day and rakes despatched by plant and wagon type, for months with no Despatch Summary Report PDF.' },
    ],
  },
  {
    id: 'reference',
    route: '/data-entry/reference',
    title: 'Reference & Records',
    description: 'Ready reckoner, major-unit daily records, unique activities and cover photos.',
    icon: '📋',
    tabs: [
      { id: 'ready-reckoner', label: 'Ready Reckoner', description: 'Unit-wise capacity and product-mix reference tables.' },
      { id: 'major-unit-daily', label: '5 ISPs Major Units Daily Records', description: 'Best-ever daily production figures for major units (Annexure-3).' },
      { id: 'cover-photos', label: 'Cover Photos', description: 'Photo library for the report cover designs: upload, browse, remove.' },
      { id: 'unique-activities', label: 'Unique Activities', description: 'Record one-off events (new unit start-ups, revivals after prolonged CR, milestones) with a title, paragraph and search tags.' },
    ],
  },
];

export function groupById(id) {
  return ENTRY_GROUPS.find((g) => g.id === id);
}

export function tabHref(tabId) {
  const group = ENTRY_GROUPS.find((g) => g.tabs.some((t) => t.id === tabId));
  return group ? `${group.route}?tab=${tabId}` : '/data-entry';
}
