'use client';

import AbpSummary from '../abp-plan/AbpSummary';

export default function AbpBfPlanView() {
  return (
    <AbpSummary
      kind="bf"
      title="BF Plan"
      description="Every blast furnace: past years, best year and best month, this year's APP and actual, and the next FY's plan from each plant's selected version. A past year is blank when the database does not have it in full."
    />
  );
}
