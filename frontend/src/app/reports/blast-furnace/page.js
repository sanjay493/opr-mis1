import { redirect } from 'next/navigation';

// The Blast Furnace reports are now tabs of /reports/techno; keep the old URL working.
export default function Page() {
  redirect('/reports/techno?tab=bf-parameters');
}
