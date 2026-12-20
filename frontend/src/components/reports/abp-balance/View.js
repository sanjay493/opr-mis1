'use client';

import AbpSummary from '../abp-plan/AbpSummary';

export default function AbpBalanceView() {
  return (
    <AbpSummary
      kind="balance"
      title="Semis & Coke Balance"
      description="Billets, blooms and slabs needed, planned and left over at each plant, and each plant's sinter and coke balance, from the selected versions."
    />
  );
}
