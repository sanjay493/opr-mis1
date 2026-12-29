import Form from '@/components/entry/rmt-plan/Form';
import AvailForm from '@/components/entry/rmt-avail/Form';

// Standalone page (Enter menu), not a tab of a grouped entry page. Two RMT
// forms share it: the Production Plan (default) and ?view=availability.
export default async function Page({ searchParams }) {
  const { view } = await searchParams;
  return view === 'availability' ? <AvailForm /> : <Form />;
}
