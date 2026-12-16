// The navbar's menu (GlobalNavbar) and the extra account / admin links it
// shows by role. Plain data module so the sitemap (app/sitemap) and the Data
// Entry hub (app/data-entry) draw the same tree; add a page here and all
// three pick it up. `desc` is the hub card's text and the sitemap tooltip.
//
// The menus follow the monthly MIS cycle, left to right:
// Upload -> Enter -> Check -> Generate -> Analyse.

export const UPLOAD = 'Upload';
export const ENTER = 'Enter';

// Each page's `subject` (one, or a list) places it on the sitemap's
// subject x menu grid; rows print in this order.
const PROD = 'Production & Stock', TECHNO = 'Techno', MINES = 'Mines', SSIPT = 'Special Steel & IPT';
const ENV = 'Coal, Power & Environment', RAIL = 'Rail Logistics', REPAIR = 'Breakdown & Capital Repair';
const COST = 'Cost & Capacity', MARKET = 'Commentary & Market', REF = 'Reference', WHOLE = 'Whole report';
export const SUBJECTS = [PROD, TECHNO, MINES, SSIPT, ENV, RAIL, REPAIR, COST, MARKET, REF, WHOLE];

export const NAV_ITEMS = [
  {
    label: UPLOAD,
    icon: '📤',
    submenu: [
      { label: 'Production, Stock & Special Steel Upload', link: '/upload', subject: [PROD, SSIPT], icon: '📤',
        desc: 'Upload plant Excel/PDF files, review the extracted production, techno and special steel data, then insert it. Also ABP plan upload.' },
      { label: 'Techno Upload', link: '/data-entry/techno', subject: TECHNO, icon: '🔧',
        desc: 'Upload each plant\'s techno files (Technopara, Flash PDF, OISCO, MCR, Morning Report…), preview and save; browse saved techno data.' },
      { label: 'Operating Plan (OP) Upload', link: '/data-entry/op-plan-upload', subject: PROD, icon: '🗓️',
        desc: 'Read a plant\'s monthly plan file (Excel / PDF), map it and save the month\'s Operating Plan.' },
      { label: 'Coal, CO2, Power, MoU & Rail Uploads', link: '/data-entry/uploads', subject: [ENV, RAIL], icon: '🛢️',
        desc: 'All-5-plants-at-once report uploads: coal consumption, CO2/Water/PM EPI, power, MoU plan, and the Rail Logistics rake files (Despatch Summary Report PDF, u_rakes_rmg.csv).' },
      { label: 'Commentary & Market Upload', link: '/data-entry/commentary-market-upload', subject: MARKET, icon: '📝',
        desc: 'Upload the monthly CMO / BigMint deck PDF: Steel Sales month + YTD bullets (p. 3.05) and the Key Prices chart (p. 2.41).' },
      { label: 'Cost Trend Excel Extractor', link: '/data-entry/cost-trend-extract', subject: COST, icon: '📊',
        desc: 'Upload an elementwise cost workbook to pull Variable and Fixed cost (Rs/T) for the Month or Till Month column.' },
      { label: 'Indian Steel Sector Performance (PIB)', link: '/data-entry/steel-sector-performance', subject: MARKET, icon: '🏗️',
        desc: 'Paste the URL of the monthly PIB (Ministry of Steel) press release, or upload its PDF, to extract the sector figures.' },
    ]
  },
  {
    label: ENTER,
    icon: '📋',
    groups: [
      {
        groupLabel: 'Manual Entry',
        children: [
          // Each is a tabbed page grouping several entry forms — see
          // components/entry/entryGroups.js for the tabs of each (the hub
          // and sitemap list those tabs, so no `desc` here).
          { label: 'Production Entry', link: '/data-entry/production-techno', subject: PROD, icon: '📊' },
          { label: 'Rail Production & Despatch (Page 18.5)', link: '/data-entry/rail-report', subject: PROD, icon: '🛤️',
            desc: 'One financial year at a time; running Apr-to-date cumulative for the open FY.' },
          { label: 'Techno & Key Parameters', link: '/data-entry/techno-entry', subject: TECHNO, icon: '⚙️' },
          { label: 'Mines Entry', link: '/data-entry/mines', subject: MINES, icon: '⛏️' },
          { label: 'Special Steel Entry', link: '/data-entry/special-steel-entry', subject: SSIPT, icon: '🔩' },
          { label: 'Directorate Commercials Input', link: '/data-entry/commentary', subject: MARKET, icon: '📝' },
          { label: 'Reference & Records', link: '/data-entry/reference', subject: REF, icon: '📋' },
        ]
      },
      {
        groupLabel: 'RMT Plan',
        children: [
          { label: 'Operating Plan (OP)', link: '/data-entry/op-plan', subject: PROD, icon: '🗓️',
            desc: 'The month\'s Operating Plan for every production unit of each plant, entered before the month starts (APP shown alongside).' },
          { label: 'RMT Plan: Remarks & IPT', link: '/data-entry/rmt-plan', subject: PROD, icon: '📝',
            desc: 'Remarks, coal requirement, IPT requirement / availability and stock for the RMT Production Plan report.' },
        ]
      },
      {
        groupLabel: '3SSPs',
        children: [
          { label: '3SSPs Performance', link: '/data-entry/special-steel-physical', subject: SSIPT, icon: '🏭',
            desc: 'Multi-year physical performance history grid for ASP / SSP / VISP.' },
          { label: 'Annual IPT Plan for 3SSPs', link: '/data-entry/special-steel-ipt', subject: SSIPT, icon: '📋',
            desc: 'Annual inter-plant-transfer requirement list for the Special Steel Plants.' },
          { label: 'Monthwise IPT Actual for 3SSPs', link: '/data-entry/special-steel-ipt-actual', subject: SSIPT, icon: '📅',
            desc: 'Monthly IPT actuals against the requirement list, auto-filled from IPT Status.' },
        ]
      },
      {
        groupLabel: 'Stock & Transfers',
        children: [
          { label: 'Opening Stock', link: '/data-entry/opening-stock', subject: PROD, icon: '📦',
            desc: 'Manage opening stock values for all items and plants at the beginning of each month.' },
          { label: 'Inter-Plant Transfer (IPT)', link: '/data-entry/ipt', subject: SSIPT, icon: '↔️',
            desc: 'Track inter-plant transfers and movements between facilities.' },
          { label: 'Conversion Data', link: '/data-entry/conversion', subject: PROD, icon: '⚡',
            desc: 'Enter monthly conversion data for SAIL consolidated.' },
          { label: 'Plant Wise Power Data', link: '/data-entry/power-data', subject: ENV, icon: '🔌',
            desc: 'Edit any month\'s power figures (plan, actual, grid, last year, cumulative) behind the PDF page Plant Wise Power Data.' },
        ]
      },
      {
        groupLabel: 'Repair & Breakdown',
        children: [
          { label: 'Capital Repair', link: '/data-entry/capital-repair', subject: REPAIR, icon: '🛠️',
            desc: 'Update unit, planned days and actual dates as Capital Repair jobs execute — feeds the Production Loss Analysis report.' },
          { label: 'Breakdown Entry', link: '/data-entry/breakdown', subject: REPAIR, icon: '⚠️',
            desc: 'Log unplanned equipment downtime, plant-wise and unit-wise. Every breakdown counts fully toward the Production Loss Analysis report.' },
        ]
      },
      {
        groupLabel: 'Rail Logistics',
        children: [
          { label: 'Rail Loading, Ore Rakes & Steel Despatch', link: '/data-entry/rail-logistics', subject: RAIL, icon: '🚆' },
          { label: 'Rakes Detention · pp. 1026–1040', link: '/data-entry/rake-detention', subject: RAIL, icon: '🚃',
            desc: 'Plant-wise rake detention from the SAIL Rail Movement Cell\'s Average Plant Detention Report — every figure entered directly.' },
        ]
      },
      {
        groupLabel: 'Targets & Cost',
        children: [
          { label: 'Techno Targets (web reports)', link: '/data-entry/targets', subject: TECHNO, icon: '🎯',
            desc: 'Annual techno-economic parameter targets by plant, shown as the Target column on the web techno reports.' },
          { label: 'Techno Targets (PDF · pp. 30–38)', link: '/data-entry/annual-target', subject: TECHNO, icon: '🎯',
            desc: 'Entered once a year per FY; shown as the Target / Norm column on the month-wise techno pages of the PDF.' },
          { label: 'Special Steel ABP · p. 24', link: '/data-entry/special-steel-abp', subject: SSIPT, icon: '🎯',
            desc: 'Annual Business Plan target per plant for all 12 months of the FY — feeds the ABP columns on the SAIL Special Steel summary.' },
          { label: 'Annual Capacity', link: '/data-entry/annual-capacity', subject: COST, icon: '🏭',
            desc: 'Rated annual capacity (\'000 T/yr) per plant/item, used for the Capacity and CU% columns on Plant Wise Performance.' },
          { label: 'Cost Trend · pp. 3.61–3.63', link: '/data-entry/cost-trend', subject: COST, icon: '💰',
            desc: 'Variable / Fixed cost of Hot Metal, Crude Steel and Saleable Steel per plant, including SAIL 5 ISPs — history, month and till-month.' },
        ]
      },
    ]
  },
  {
    label: 'Check',
    icon: '✅',
    submenu: [
      { label: 'Missing Data Checklist', link: '/todo/missing-data', subject: WHOLE, icon: '📋' },
      { label: 'Techno Verification', link: '/reports/techno?tab=verification', subject: TECHNO, icon: '🔍' },
      { label: 'Upcoming Jobs', link: '/todo', subject: WHOLE, icon: '✅' },
      { label: 'Daily Work Log', link: '/worklog', subject: WHOLE, icon: '📝' },
      { label: 'Whiteboard', link: '/whiteboard', subject: WHOLE, icon: '✏️' },
    ]
  },
  {
    label: 'Generate',
    icon: '🖨️',
    groups: [
      {
        groupLabel: 'Reports',
        children: [
          { label: 'OMI Report (PDF)', link: '/report', subject: WHOLE, icon: '📈' },
          { label: 'ABP', link: '/reports/abp', subject: WHOLE, icon: '🎯' },
          { label: 'External & Routine Reports', link: '/reports/external', subject: WHOLE, icon: '📮' },
          { label: 'Plant Month Data (API & Excel)', link: '/reports/external?tab=plant-month-data', subject: WHOLE, icon: '🔗',
            desc: 'Any plant, any month: all production and techno data as the API URL for other systems, an Excel download and a preview.' },
        ]
      },
      {
        groupLabel: 'Techno',
        children: [
          { label: 'Month & Till Month', link: '/reports/techno-monthly', subject: TECHNO, icon: '📅',
            desc: 'Plant-wise major techno parameters for a month (or a From–To period) with till-month, CPLY and target — as on page 27 of the PDF; Excel and PDF download.' },
          { label: 'Parameter Trends', link: '/reports/techno-dashboard', subject: TECHNO, icon: '📈',
            desc: 'Month-wise trend charts of selected techno parameters for one plant or all plants.' },
          { label: 'Custom Report', link: '/reports/techno-custom', subject: TECHNO, icon: '🧩',
            desc: 'Pick the parameters and plants to build your own techno table; Excel and PDF download.' },
        ]
      },
      {
        groupLabel: 'BFs Techno & Benchmarking',
        children: [
          { label: 'BF Furnace-wise', link: '/reports/techno-bf-furnace', subject: TECHNO, icon: '🔥',
            desc: 'Furnace-wise techno parameters for any SAIL blast furnace: a month range with its cumulative, or full FYs side by side.' },
          { label: 'BF Parameters', link: '/reports/bf-parameters', subject: TECHNO, icon: '🏭',
            desc: 'Blast furnace parameters month-wise for the selected FY, furnace by furnace with shop and SAIL rows, past FYs, APP and Cum; Excel download.' },
          { label: 'Large BF Benchmarking', link: '/reports/bf-benchmark', subject: TECHNO, icon: '📊',
            desc: 'SAIL vs external large blast furnaces benchmarking.' },
        ]
      },
    ]
  },
  {
    label: 'Analyse',
    icon: '📊',
    groups: [
      {
        groupLabel: 'Reports',
        children: [
          { label: 'Production Reports', link: '/reports/production-analysis', subject: PROD, icon: '📊' },
          { label: 'Plan vs Actual & Mills', link: '/reports/excel', subject: PROD, icon: '📗' },
          { label: 'Iron Ore Mines', link: '/reports/mines', subject: MINES, icon: '⛏️' },
          { label: 'Special Steel & IPT', link: '/reports/special-steel-ipt', subject: SSIPT, icon: '🔩' },
          { label: 'Cost of Production', link: '/reports/cost-production', subject: COST, icon: '💰' },
          { label: 'Loss, Breakdown & Capital Repair', link: '/reports/loss-breakdown', subject: REPAIR, icon: '🛠️' },
          { label: 'Rail Logistics', link: '/reports/logistics', subject: RAIL, icon: '🚆' },
        ]
      },
      {
        groupLabel: 'Highlights & Records',
        children: [
          { label: 'Highlights & Records', link: '/reports/highlights-records', subject: PROD, icon: '🏆' },
          { label: 'Production Records', link: '/records', subject: PROD, icon: '📊' },
        ]
      },
      {
        groupLabel: 'Dashboards',
        children: [
          { label: 'Techno Summary', link: '/data-entry/techno-summary', subject: TECHNO, icon: '📈',
            desc: 'Techno performance summary for a financial year, comparing BF and SMS parameters across the 5 plants.' },
          { label: 'Techno Period Analysis', link: '/reports/techno-period', subject: TECHNO, icon: '📆',
            desc: 'Major techno parameters for any chosen months (calendar year, Jan–Nov, FY or ticked months), plants and SAIL, with monthly values and HM/CS weights; Excel download.' },
          { label: 'HM & CS', link: '/reports/hm-cs', subject: PROD, icon: '🔥',
            desc: 'Hot metal, HM sent to PCM & others and crude steel for the 5 plants by month for a financial year, with the CS to HM ratio.' },
          { label: 'Coal Consumption', link: '/data-entry/coal-consumption', subject: ENV, icon: '⛏️',
            desc: 'Indigenous and imported coal consumption across all 5 plants, plus SAIL receipt / consumption / stock.' },
          { label: 'CO2 / Water / PM', link: '/data-entry/co2-water-pm', subject: ENV, icon: '🌫️',
            desc: 'Specific CO2 emission, water consumption and PM emission across all 5 plants.' },
        ]
      },
    ]
  },
  {
    label: 'API',
    icon: '🔗',
    link: '/reports/external?tab=plant-month-data'
  },
  {
    label: 'Sitemap',
    icon: '🗺️',
    link: '/sitemap'
  },
];

// Every page link in the menu above, so the sitemap can skip a grouped page's
// tab that the menu already lists on its own.
export const NAV_LINKS = new Set(NAV_ITEMS.flatMap((it) => [
  it.link, ...(it.submenu || []).map((c) => c.link),
  ...(it.groups || []).flatMap((g) => g.children.map((c) => c.link)),
]).filter(Boolean));

// The account dropdown's links (GlobalNavbar; the admin ones for admins only).
export const ACCOUNT_LINKS = [
  { label: 'My Profile', link: '/profile', icon: '👤' },
];
export const ADMIN_LINKS = [
  { label: 'Manage Users', link: '/admin/users', icon: '🛠️' },
  { label: 'Allowed Emails', link: '/admin/allowed-emails', icon: '✉️' },
  { label: 'API Keys', link: '/admin/api-keys', icon: '🔑' },
  { label: 'Activity Log', link: '/admin/activity-log', icon: '📜' },
  { label: 'Backup & Restore', link: '/admin/backup', icon: '💾' },
  { label: 'Site Visits', link: '/admin/site-visits', icon: '🌐' },
];
