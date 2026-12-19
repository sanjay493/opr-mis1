const DSP_HM_ITEMS = ['Hot Metal to ASP', 'Hot Metal to PCM'];

// { month, till } from GET /api/production-fy data; a side is null when any
// figure it needs is missing, so a partial sum is never filled in.
export function dspHmToPcm(data, reportMonth) {
  const items = data.plants.find((p) => p.plant === 'DSP')?.items || [];
  const sumOver = (months) => {
    const vals = DSP_HM_ITEMS.flatMap((name) => {
      const actual = items.find((it) => it.item_name === name)?.actual;
      return months.map((m) => actual?.[m] ?? null);
    });
    return vals.includes(null) ? null : Number(vals.reduce((a, b) => a + b, 0).toFixed(3));
  };
  return { month: sumOver([reportMonth]), till: sumOver(data.months.filter((m) => m <= reportMonth)) };
}
