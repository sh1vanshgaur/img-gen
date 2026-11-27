export function Mascot({ color = 'pink' }: { color?: string }) {
  return <svg viewBox="0 0 52 52" width="44" height="44" aria-hidden="true" className="mascot" data-color={color}>
    <rect x="1" y="1" width="50" height="50" rx="15" fill="var(--mascot, var(--pink))" />
    <path d="M13 29c-4-1-6-7-3-10 2-3 6-3 8-2 0-6 10-10 15-2 6-2 11 3 9 8-1 3-3 5-6 5l-1 9H16Z" fill="#fff9eb" stroke="#56382c" strokeWidth="2" strokeLinejoin="round" />
    <path d="M16 32h20" fill="none" stroke="#56382c" strokeWidth="2" />
    <g className="mascot-eyes" fill="#56382c"><circle cx="22" cy="26" r="1.5" /><circle cx="30" cy="26" r="1.5" /></g>
    <path d="M24 28q2 2 4 0" fill="none" stroke="#56382c" strokeLinecap="round" />
  </svg>
}
