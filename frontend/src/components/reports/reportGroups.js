// Grouped report pages: each group is one route with a tab per report.
// A tab's `id` is the report's old route slug — /reports/<id> still exists
// and redirects to `${group.route}?tab=<id>` (see tabHref), so old links
// and bookmarks keep working. The reports themselves live in
// components/reports/<id>/View.js (loaded by ReportTabs).
//
// Tabs that share a `menu` name are shown in the tab strip as one dropdown
// (at the position of the first of them) instead of one tab each.
//
// Plain data module (no 'use client') so the server-side redirect pages can
// import it too.

export const REPORT_GROUPS = [
  {
    id: 'production-analysis',
    route: '/reports/production-analysis',
    title: 'Production Reports',
    description: 'Month-wise production, trends, unit-wise queries and item-wise production.',
    icon: '📊',
    tabs: [
      { id: 'production-fy', label: 'Production', description: 'All plants, all items — actual/plan figures month-wise for a financial year, or year-wise for the last 12 financial years.' },
      { id: 'production-trend', label: 'HM/CS/FS/Saleable Steel Trend', description: 'Year-wise trend of Hot Metal, Crude Steel, Finished Steel and Saleable Steel.' },
      { id: 'production-query', label: 'Unit-wise Production Query', description: 'Ad-hoc unit-wise production lookup across months.' },
      { id: 'production-items', label: 'Production Items (Month & Unit-wise)', description: 'Oven Pushing / Sinter / Hot Metal / Crude Steel / Pig Iron / Finished Steel / Saleable Steel.' },
    ],
  },
  {
    id: 'techno',
    route: '/reports/techno',
    title: 'Techno Reports',
    description: 'Techno data verification. The techno and BF reports are their own pages under Generate.',
    icon: '⚙️',
    tabs: [
      { id: 'verification', label: 'Data Verification', description: 'Check a month of techno data: missing and out-of-range values per plant.' },
    ],
  },
  {
    id: 'special-steel-ipt',
    route: '/reports/special-steel-ipt',
    title: 'Special Steel & IPT',
    description: 'Special steel orders vs actual, inter-plant transfers and Special Steel Plants physical performance.',
    icon: '🔩',
    tabs: [
      { id: 'special-steel-fy', label: 'Special Steel (Order vs Actual, FY)', description: 'Special steel orders vs actual despatch, financial-year view.' },
      { id: 'ipt-fy', label: 'IPT (Plan vs Actual, FY)', description: 'Inter-plant transfer plan vs actual, financial-year view.' },
      { id: 'special-steel-physical', label: 'Special Steel Plants Physical Performance', description: 'Multi-year history for ASP / SSP / VISP.' },
    ],
  },
  {
    id: 'mines',
    route: '/reports/mines',
    title: 'Iron Ore Mines',
    description: 'Mine-level production, despatch and sales, month-wise.',
    icon: '⛏️',
    tabs: [
      { id: 'iron-ore-mines', label: 'Iron Ore Mines (Month-wise)', description: 'Mine-level production, despatch and sales, month-wise.' },
      { id: 'mines-group-wise', label: 'Iron Ore Mines (Mine & Group-wise)', description: 'Mine-wise and group-wise Plan vs Actual, month-wise, for Production, Despatch (by Captive/Sales/Pellet Conversion) and Reported Production; Excel download.' },
      { id: 'coal-flux-mines', label: 'Coal & Flux Mines (Month-wise)', description: 'Coal and flux (limestone, dolomite) mines Production and Despatch, App vs Actual month-wise for a selected FY.' },
      { id: 'mines-performance', label: 'Mines Production Performance', description: 'Mine, group and SAIL production, despatch, reported production and booked quantity against plan and last year (pages 5-6 layout); Excel and PDF download.' },
    ],
  },
  {
    id: 'cost-production',
    route: '/reports/cost-production',
    title: 'Cost of Production',
    description: 'BF Coke, Sinter, Hot Metal, Crude Steel and Saleable Steel cost of production, all plants, monthly or yearly.',
    icon: '💰',
    tabs: [
      { id: 'production-cost', label: 'Cost of Production (Monthly / Yearly)', description: 'Rs/T Total, Variable and Fixed cost of BF Coke, Sinter, Hot Metal, Crude Steel and Saleable Steel for every plant; Excel and PDF download.' },
    ],
  },
  {
    id: 'logistics',
    route: '/reports/logistics',
    title: 'Rail Logistics',
    description: 'Iron & steel rake loading and despatch from the Rail Movement Cell, with plan attainment and history.',
    icon: '🚆',
    tabs: [
      { id: 'rake-despatch', label: 'Rake Despatch', description: 'Monthly rakes per plant vs plan, seven-year trend, run-rate to FY end, wagon-type mix, export and the Despatch Summary Report tables.' },
    ],
  },
  {
    id: 'loss-breakdown',
    route: '/reports/loss-breakdown',
    title: 'Loss, Breakdown & Capital Repair',
    description: 'Production loss analysis, breakdown events and capital repair plan vs actual.',
    icon: '🛠️',
    tabs: [
      { id: 'production-loss-analysis', label: 'Production Loss Analysis', description: 'HM/CS/FS shortfall vs ABP explained by capital repair and breakdowns.' },
      { id: 'breakdown-analysis', label: 'Breakdown Analysis', description: 'Cross-plant breakdown events — filter, sort and chart.' },
      { id: 'capital-repair-calendar', label: 'Capital Repair Plan vs Actual', description: 'Gantt-style calendar: which months each unit was scheduled vs actually under repair.' },
      { id: 'bd-cr-log', label: 'Breakdown & CR Log', description: 'Per plant, unit by unit: every breakdown and actual capital repair, month by month in date order.' },
    ],
  },
  {
    id: 'highlights-records',
    route: '/reports/highlights-records',
    title: 'Highlights & Records',
    description: 'Production highlights, major production summary, the monthly records matrix, best techno parameters and unique activities.',
    icon: '🏆',
    tabs: [
      { id: 'highlights', label: 'Production Highlights', description: 'Best-ever and notable production highlights.' },
      { id: 'major-production', label: 'Major Production (Month & Till Month)', description: 'Major items, month and till-month figures.' },
      { id: 'records-matrix', label: 'Monthly Records Matrix', description: 'Month-wise best-ever record matrix across items.' },
      { id: 'techno-records', label: 'Best Techno Matrix', description: 'Month-wise best-ever Major 12 and BF-wise Iron Making techno parameters (lower is best for consumption rates).' },
      { id: 'techno-best-periods', label: 'Best Techno Month & Year', description: 'Top 3 months ever and top 3 financial years (March cumulative) for the Major 12 and BF-wise Iron Making techno parameters, plant-wise and SAIL.' },
      { id: 'techno-best-plants', label: 'Best Techno Plant', description: 'Per techno parameter, the 3 best plants / SMS shops with their best month or best year (March cumulative); BF parameters show the best furnaces and the best BF shops.' },
      { id: 'unique-activities', label: 'Unique Activities', description: 'New unit start-ups, revivals after prolonged capital repair and other one-off milestones, searchable by text and tag.' },
    ],
  },
  {
    id: 'excel',
    route: '/reports/excel',
    title: 'Plan vs Actual & Mills',
    description: 'Production against OP / APP / MoU, plant-wise performance of main items, the APP / MoU vs actual trend, mills performance and the product-mix report.',
    icon: '📗',
    tabs: [
      { id: 'op-comparison', label: 'OP vs APP vs Actual', description: 'Production against the monthly Operating Plan and the Annual Plan, month and till month, plant-wise and SAIL.' },
      { id: 'plant-performance-items', label: 'Plant Wise Performance (APP & MoU)', description: 'Plant Wise Performance of Main Items against APP and MoU; Excel and PDF download.' },
      { id: 'pmix-fy', label: 'Pmix Report (Year-wise)', description: 'Product-mix report, financial-year view.' },
      { id: 'app-actual-trend', label: 'APP / MoU vs Actual Trend', description: 'FY trend of plan (APP or MoU) against actual for HM, Crude Steel, Saleable Steel, Saleable production and Finished Steel, plant-wise with quarter, half-year and FY totals; Excel and PDF download.' },
      { id: 'mills-performance', label: 'Mills Performance', description: 'Mill-wise production of the five plants against the monthly APP, with capacity and quarter, half-year, FY and Apr-to-date totals; Excel and PDF download.' },
    ],
  },
  {
    id: 'abp',
    route: '/reports/abp',
    title: 'ABP',
    description: 'The Annual Business Plan: performance so far, each plant\'s plan for the coming year, and the SAIL tables made from it.',
    icon: '🎯',
    tabs: [
      { id: 'production-projection', label: 'Production Projection', description: 'Hot Metal, Crude Steel, Saleable Steel and Finished Steel for any FY: capacities, last three years, APP, MoU, best months, and the full-year projection (actual + running month OP + remaining APP) and pro-rated estimate; Excel and PDF download.' },
      { id: 'abp-mills', label: 'Saleable Steel & Mills Performance', description: 'Mill-wise production with Finished Steel, Semis, Saleable Steel and % Finished Steel for any FY: installed capacity, last four years, best achieved, ABP, Likely (actual + running month OP + remaining APP) and best month; Excel and PDF download.' },
      { id: 'abp-plan', label: 'Plant Plan', description: 'Each plant\'s plan for the coming FY in named versions: furnace, converter, mill, sinter and coke inputs with everything else calculated; compare versions; Excel and PDF download.' },
      { id: 'abp-bf-plan', label: 'BF Plan', description: 'Every blast furnace: past years, best year and month, APP and actual, and the coming FY\'s plan; Excel and PDF download.' },
      { id: 'abp-sms-plan', label: 'SMS Plan', description: 'Every steel melting shop: past years, best heat weight, ABP and actual, and the coming FY\'s plan; Excel and PDF download.' },
      { id: 'abp-balance', label: 'Semis & Coke Balance', description: 'Billet, bloom and slab surplus or shortage and the sinter and coke balance of the five plants for the coming FY; Excel and PDF download.' },
    ],
  },
  {
    id: 'external',
    route: '/reports/external',
    title: 'External Reports',
    description: 'Reports formatted for submission outside SAIL MIS.',
    icon: '📮',
    tabs: [
      { id: 'new-facilities', label: 'New Facilities (Annexure-III)', description: 'New facilities annexure.' },
      { id: 'steel-bulletin', menu: 'Routine Reports', label: 'Inputs for Steel Bulletin', description: 'Inputs feeding the Steel Bulletin.' },
      { id: 'cmd-monthly-report', menu: 'Routine Reports', label: 'CMD Monthly Activity Report', description: 'SAIL: Monthly Activity Report for the CMD Office (.docx) for any month, with editable significant events and areas of concern.' },
      { id: 'one-page-report', menu: 'Routine Reports', label: '1-Page Report', description: 'Single-page summary report.' },
      { id: 'do-letter', menu: 'Routine Reports', label: 'Monthly DO Letter', description: 'Monthly DO letter with Annexure remarks.' },
      { id: 'jpc-report', menu: 'Routine Reports', label: 'JPC Monthly Report', description: 'JPC monthly report export.' },
      { id: 'rmt-plan', menu: 'Routine Reports', label: 'RMT Production Plan', description: 'The RMT meeting monthly production plan: HM / Crude / Saleable Steel APP and OP against last month and last year, Oven Pushing, Sinter, Pig Iron, IPT requirement / availability and stock; PDF and Excel download.' },
      { id: 'parl-production-performance', menu: 'Parliament Annexures', label: 'Annexure-II Production Performance', description: 'Plant-wise HM / Crude Steel / Saleable Steel: capacity, APP and MoU target, actual, % fulfilment, % growth and % capacity utilisation for past FYs, the annual APP / MoU and the period; Excel and PDF download.' },
      { id: 'parl-production-history', menu: 'Parliament Annexures', label: 'Production History', description: 'HM / Crude Steel / Saleable Steel / Pig Iron actual by plant for past FYs, the period, its CPLY and % growth; Excel and PDF download.' },
      { id: 'parl-techno-history', menu: 'Parliament Annexures', label: 'Annexure-III Techno History', description: 'BF productivity, coke rate and energy consumption by plant for past FYs, the period, its CPLY and % improvement; Excel and PDF download.' },
      { id: 'board-note', label: 'Quarterly Board Note', description: 'Quarterly Board Note (production performance) for any FY and quarter, with editable narrative.' },
      { id: 'secretary-review', label: 'Secretary Review (PPTX)', description: 'Monthly Secretary Review operations deck (.pptx) with editable narrative.' },
      { id: 'sefi', label: 'SEFI Report', description: 'SEFI report.' },
      { id: 'plant-month-data', label: 'Plant Month Data (API)', description: 'All production and techno data of one plant for one month, as JSON: the API URL for other systems, a download and a preview.' },
    ],
  },
];

export function groupById(id) {
  return REPORT_GROUPS.find((g) => g.id === id);
}

export function tabHref(tabId) {
  const group = REPORT_GROUPS.find((g) => g.tabs.some((t) => t.id === tabId));
  return group ? `${group.route}?tab=${tabId}` : '/reports';
}
