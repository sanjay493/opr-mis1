import { redirect } from 'next/navigation';

// Old URL of the Blast Furnace reports; BF Parameters is now its own page.
export default function Page() {
  redirect('/reports/bf-parameters');
}
