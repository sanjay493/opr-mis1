import React from 'react';
import CoverTemplate from './CoverTemplate';
import AtAGlanceTemplate from './AtAGlanceTemplate';
import BestEverHighlightsTemplate from './BestEverHighlightsTemplate';
import BestCalendarMonthTemplate from './BestCalendarMonthTemplate';
import SummaryTemplate from './SummaryTemplate';
import TableTemplate from './TableTemplate';
import TrendTemplate from './TrendTemplate';
import TrendYearlyTemplate from './TrendYearlyTemplate';
import MonthWiseProductionTemplate from './MonthWiseProductionTemplate';
import PlantWisePerformanceTemplate from './PlantWisePerformanceTemplate';
import ConcastPerformanceTemplate from './ConcastPerformanceTemplate';
import ProductionByProcessTemplate from './ProductionByProcessTemplate';
import CatWiseSaleableTemplate from './CatWiseSaleableTemplate';
import SegmentWiseTemplate from './SegmentWiseTemplate';
import SpecialSteelTemplate from './SpecialSteelTemplate';
import OpeningStockTemplate from './OpeningStockTemplate';
import IptStatusTemplate from './IptStatusTemplate';
import BfLargeAnnexureTemplate from './BfLargeAnnexureTemplate';
import SailMinesTemplate from './SailMinesTemplate';
import SpecialSteelPhysicalTemplate from './SpecialSteelPhysicalTemplate';
import TechnoParamsTemplate from './TechnoParamsTemplate';
import CapitalRepairTemplate from './CapitalRepairTemplate';
import KeyHighlightsTemplate from './KeyHighlightsTemplate';
import KeyParametersTemplate from './KeyParametersTemplate';
import CoalConsumptionTemplate from './CoalConsumptionTemplate';
import CoalReceiptStockTemplate from './CoalReceiptStockTemplate';
import PowerDataTemplate from './PowerDataTemplate';
import EpiTemplate from './EpiTemplate';
import SteelSectorPerformanceTemplate from './SteelSectorPerformanceTemplate';
import CostTrendTemplate from './CostTrendTemplate';
import RailReportTemplate from './RailReportTemplate';
import MarketPricesTemplate from './MarketPricesTemplate';
import MacroIndicatorsTemplate from './MacroIndicatorsTemplate';
import ReadyReckonerTemplate from './ReadyReckonerTemplate';
import ReadyReckonerSeparatorTemplate from './ReadyReckonerSeparatorTemplate';
import MajorUnitRecordsTemplate from './MajorUnitRecordsTemplate';
import MajorUnitRecordsSeparatorTemplate from './MajorUnitRecordsSeparatorTemplate';
import Sail8TrendAnnexureTemplate from './Sail8TrendAnnexureTemplate';
import Sail8TrendSeparatorTemplate from './Sail8TrendSeparatorTemplate';
import SailMines10yrTemplate from './SailMines10yrTemplate';
import SteelSalesPerformanceTemplate from './SteelSalesPerformanceTemplate';
import MinesPerformanceTemplate from './MinesPerformanceTemplate';
import SpecialSteelDonutTemplate from './SpecialSteelDonutTemplate';
import SpecialSteelTrendTemplate from './SpecialSteelTrendTemplate';
import { RakeDetentionDetailTemplate, RakeDetentionSummaryTemplate, RakeDetentionTrendTemplate } from './RakeDetentionTemplates';
import MiningLeasesTemplate from './MiningLeasesTemplate';
import { RailLogisticsLoadingTemplate, RailLogisticsMinesTemplate, RailLogisticsSummaryTemplate, RailLogisticsHistoryTemplate, RailLogisticsWagonTemplate } from './RailLogisticsTemplates';

// Page types whose template draws its own title, so the generic
// title/subtitle block above the content is skipped for them.
const SELF_TITLED_TYPES = new Set([
  'cover', 'index', 'at_a_glance', 'summary', 'page4_table', 'performance_summary_table',
  'trend_yearly', 'trend_combined', 'concast_performance', 'prod_by_process', 'catwise_saleable',
  'segment_wise', 'special_steel', 'opening_stock', 'ipt_status', 'techno_params', 'capital_repair',
  'key_highlights', 'key_parameters', 'bf_large_annexure', 'coal_consumption', 'coal_receipt_stock',
  'power_data', 'epi', 'steel_sector_performance', 'sail_mines', 'special_steel_physical',
  'best_ever_highlights', 'best_calendar_month', 'cost_trend', 'ready_reckoner',
  'ready_reckoner_separator', 'major_unit_records', 'major_unit_records_separator',
  'sail8_trend_annexure', 'sail8_trend_separator', 'sail_mines_10yr',
  'steel_sales_performance', 'mines_performance', 'special_steel_donut', 'special_steel_trend',
  'rake_detention_detail', 'rake_detention_summary', 'rake_detention_trend',
  'rail_logistics_loading', 'rail_logistics_mines', 'rail_logistics_summary', 'rail_logistics_history', 'rail_logistics_wagon',
  'mining_leases',
]);

function IndexTemplate({ data, onCellChange }) {
  const { rows = [] } = data || {};

  const handleRowChange = (rowIndex, key, newVal) => {
    const updatedRows = [...rows];
    updatedRows[rowIndex] = {
      ...updatedRows[rowIndex],
      [key]: newVal
    };
    onCellChange({ ...data, rows: updatedRows });
  };

  return (
    <div className="report-table-wrapper" style={{ marginTop: '8px' }}>
      <h2 className="page2-heading">Index</h2>
      <table className="report-table page2-table" style={{ width: '100%', tableLayout: 'fixed' }}>
        <thead>
          <tr>
            <th style={{ width: '8%', textAlign: 'center' }}>S.No.</th>
            <th style={{ width: '77%', textAlign: 'left' }}>Contents</th>
            <th style={{ width: '15%', textAlign: 'center' }}>Page</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => (
            <tr key={idx}>
              <td className="sno" style={{ verticalAlign: 'top' }}>
                <input
                  type="text"
                  className="editor-input"
                  style={{ color: 'black', textAlign: 'center', width: '100%', fontWeight: 'bold' }}
                  value={row.sno}
                  onChange={(e) => handleRowChange(idx, 'sno', e.target.value)}
                />
              </td>
              <td style={{ textAlign: 'left', wordWrap: 'break-word', whiteSpace: 'normal', verticalAlign: 'top' }}>
                <textarea
                  className="editor-input"
                  style={{
                    color: 'black',
                    textAlign: 'left',
                    width: '100%',
                    resize: 'none',
                    background: 'transparent',
                    border: 'none',
                    fontFamily: 'inherit',
                    lineHeight: '1.4',
                    verticalAlign: 'top'
                  }}
                  rows={1}
                  value={row.title}
                  onChange={(e) => handleRowChange(idx, 'title', e.target.value)}
                />
              </td>
              <td className="center" style={{ textAlign: 'center', verticalAlign: 'top' }}>
                <input
                  type="text"
                  className="editor-input"
                  style={{ color: 'black', textAlign: 'center', width: '100%' }}
                  value={row.page_range}
                  onChange={(e) => handleRowChange(idx, 'page_range', e.target.value)}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function PageRenderer({ pageData, onCellChange, selectedMonth, totalPages, displayPageNumber }) {
  if (!pageData) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#64748b' }}>
        No page selected
      </div>
    );
  }

  const renderContent = () => {
    switch (pageData.type) {
      case 'cover':
        return <CoverTemplate data={pageData} />;
      case 'index':
        return <IndexTemplate data={pageData} onCellChange={onCellChange} />;
      case 'at_a_glance':
        return <AtAGlanceTemplate data={pageData} />;
      case 'best_ever_highlights':
        return <BestEverHighlightsTemplate data={pageData} />;
      case 'best_calendar_month':
        return <BestCalendarMonthTemplate data={pageData} />;
      case 'summary':
        return <SummaryTemplate data={pageData} onCellChange={onCellChange} selectedMonth={selectedMonth} />;
      case 'page4_table':
        return <MonthWiseProductionTemplate data={pageData} onCellChange={onCellChange} selectedMonth={selectedMonth} />;
      case 'performance_summary_table':
        return <PlantWisePerformanceTemplate data={pageData} onCellChange={onCellChange} selectedMonth={selectedMonth} />;
      case 'table':
        return <TableTemplate data={pageData} onCellChange={onCellChange} />;
      case 'trend':
        return <TrendTemplate data={pageData} onCellChange={onCellChange} />;
      case 'trend_yearly':
      case 'trend_combined':
        return <TrendYearlyTemplate data={pageData} />;
      case 'concast_performance':
        return <ConcastPerformanceTemplate data={pageData} selectedMonth={selectedMonth} />;
      case 'prod_by_process':
        return <ProductionByProcessTemplate data={pageData} selectedMonth={selectedMonth} />;
      case 'catwise_saleable':
        return <CatWiseSaleableTemplate data={pageData} />;
      case 'segment_wise':
        return <SegmentWiseTemplate data={pageData} />;
      case 'special_steel':
        return <SpecialSteelTemplate data={pageData} />;
      case 'opening_stock':
        return <OpeningStockTemplate data={pageData} />;
      case 'ipt_status':
        return <IptStatusTemplate data={pageData} />;
      case 'techno_params':
        return <TechnoParamsTemplate data={pageData} />;
      case 'capital_repair':
        return <CapitalRepairTemplate data={pageData} />;
      case 'key_highlights':
        return <KeyHighlightsTemplate data={pageData} />;
      case 'key_parameters':
        return <KeyParametersTemplate data={pageData} />;
      case 'bf_large_annexure':
        return <BfLargeAnnexureTemplate data={pageData} />;
      case 'sail_mines':
        return <SailMinesTemplate data={pageData} />;
      case 'special_steel_physical':
        return <SpecialSteelPhysicalTemplate data={pageData} />;
      case 'coal_consumption':
        return <CoalConsumptionTemplate data={pageData} />;
      case 'coal_receipt_stock':
        return <CoalReceiptStockTemplate data={pageData} />;
      case 'power_data':
        return <PowerDataTemplate data={pageData} />;
      case 'epi':
        return <EpiTemplate data={pageData} />;
      case 'steel_sector_performance':
        return <SteelSectorPerformanceTemplate data={pageData} />;
      case 'cost_trend':
        return <CostTrendTemplate data={pageData} />;
      case 'rail_report':
        return <RailReportTemplate data={pageData} />;
      case 'market_prices':
        return <MarketPricesTemplate data={pageData} />;
      case 'macro_indicators':
        return <MacroIndicatorsTemplate data={pageData} />;
      case 'mining_leases':
        return <MiningLeasesTemplate data={pageData} />;
      case 'ready_reckoner':
        return <ReadyReckonerTemplate data={pageData} />;
      case 'ready_reckoner_separator':
        return <ReadyReckonerSeparatorTemplate data={pageData} />;
      case 'major_unit_records':
        return <MajorUnitRecordsTemplate data={pageData} />;
      case 'major_unit_records_separator':
        return <MajorUnitRecordsSeparatorTemplate data={pageData} />;
      case 'sail8_trend_annexure':
        return <Sail8TrendAnnexureTemplate data={pageData} />;
      case 'sail_mines_10yr':
        return <SailMines10yrTemplate data={pageData} />;
      case 'sail8_trend_separator':
        return <Sail8TrendSeparatorTemplate data={pageData} />;
      case 'steel_sales_performance':
        return <SteelSalesPerformanceTemplate data={pageData} />;
      case 'mines_performance':
        return <MinesPerformanceTemplate data={pageData} />;
      case 'special_steel_donut':
        return <SpecialSteelDonutTemplate data={pageData} />;
      case 'special_steel_trend':
        return <SpecialSteelTrendTemplate data={pageData} />;
      case 'rake_detention_detail':
        return <RakeDetentionDetailTemplate data={pageData} />;
      case 'rake_detention_summary':
        return <RakeDetentionSummaryTemplate data={pageData} />;
      case 'rake_detention_trend':
        return <RakeDetentionTrendTemplate data={pageData} />;
      case 'rail_logistics_loading':
        return <RailLogisticsLoadingTemplate data={pageData} />;
      case 'rail_logistics_mines':
        return <RailLogisticsMinesTemplate data={pageData} />;
      case 'rail_logistics_summary':
        return <RailLogisticsSummaryTemplate data={pageData} />;
      case 'rail_logistics_history':
        return <RailLogisticsHistoryTemplate data={pageData} />;
      case 'rail_logistics_wagon':
        return <RailLogisticsWagonTemplate data={pageData} />;
      default:
        return (
          <div style={{ padding: '20px', fontSize: '10pt', color: '#64748b' }}>
            Unsupported page type: {pageData.type}
          </div>
        );
    }
  };

  const isLandscape = pageData.orientation === 'landscape';
  // Header/footer only appear from page 3 onward (cover + index are front
  // matter); numbering restarts at 1 there, matching the generated PDF.
  // displayPageNumber comes from the parent's PAGE_DISPLAY_NUMBER map (see
  // report/page.js) rather than a `pageData.page - 2` formula here, since
  // sentinel pages (e.g. "MIS at a Glance" at internal id 2.5) make the
  // page-id sequence non-consecutive — there's no closed-form arithmetic
  // from id to display position anymore.
  const showHeaderFooter = (pageData.page || 0) > 2;
  const resolvedDisplayPageNumber = displayPageNumber ?? (pageData.page || 0) - 2;
  const displayTotalPages = (totalPages || 48) - 2;

  const deptBadge = pageData.dept_badge;
  // CSS-safe page-number class suffix, e.g. 29.5 -> "29-5" — a raw
  // "pg-29.5" class parses as two chained selectors in any CSS rule
  // written as .pg-29.5 (class "pg-29" AND class "5" — never matches a
  // real element, which only ever carries the single class "pg-29.5"),
  // so every globals.css rule targeting a sentinel float page id by class
  // silently never applied. Mirrors pdf.py's own _pgclass() filter, which
  // fixed the identical bug on the PDF side.
  const pgClass = pageData.page != null ? ` pg-${String(pageData.page).replace(/\./g, '-')}` : '';

  return (
    <div className={`a4-page${isLandscape ? ' landscape' : ''}${pgClass}`}>
      {/* Corner department badge (pages 3+; group/side computed server-side) */}
      {deptBadge && (
        <div className={`dept-badge side-${deptBadge.side} grp-${deptBadge.group}`}>
          Operations Directorate
        </div>
      )}

      {/* Header (hidden on cover/index pages for cleaner design) */}
      {showHeaderFooter && (
        <div className="report-header">
          Steel Authority of India Limited - Operations Monthly Informatics
        </div>
      )}

      {/* Main Body */}
      <div className="report-body">
        {!SELF_TITLED_TYPES.has(pageData.type) && (
          <div className="report-title-section">
            <h2>{pageData.title}</h2>
            {pageData.subtitle && <h3>{pageData.subtitle}</h3>}
          </div>
        )}
        {renderContent()}
      </div>

      {/* Footer (hidden on cover/index pages) */}
      {showHeaderFooter && (
        <div className="report-footer">
          <div>Prepared by: MIS Group</div>
          <div>Page {resolvedDisplayPageNumber} of {displayTotalPages}</div>
        </div>
      )}
    </div>
  );
}
