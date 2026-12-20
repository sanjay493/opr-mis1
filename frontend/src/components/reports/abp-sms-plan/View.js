'use client';

import AbpSummary from '../abp-plan/AbpSummary';

export default function AbpSmsPlanView() {
  return (
    <AbpSummary
      kind="sms"
      title="SMS Plan"
      description="Every steel melting shop: past years, best year, best month's heat weight, this year's ABP and actual, and the next FY's plan (heat weight, heats per day, converter days) from each plant's selected version."
    />
  );
}
