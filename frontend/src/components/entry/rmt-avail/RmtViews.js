import Link from 'next/link';
import { wb } from '../EntryUI';

// Switch between the two RMT entry forms that share /data-entry/rmt-plan.
export default function RmtViews({ active }) {
  const tab = (id, href, label) => (
    <Link href={href} className={wb.btn} aria-current={active === id ? 'page' : undefined}
          style={active === id ? { fontWeight: 700, textDecoration: 'underline' } : undefined}>{label}</Link>
  );
  return (
    <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
      {tab('plan', '/data-entry/rmt-plan', 'Production Plan')}
      {tab('availability', '/data-entry/rmt-plan?view=availability', 'Availability')}
    </div>
  );
}
