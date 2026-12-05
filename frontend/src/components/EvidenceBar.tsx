const cls = (label: string) =>
  label.startsWith('Strong') ? 'strong' : label.startsWith('Good') ? 'good' : label.startsWith('Some') ? 'some' : label.startsWith('Limited') ? 'limited' : 'none'

export default function EvidenceBar({ bar, label }: { bar: string; label: string }) {
  return <span className={`bar ${cls(label)}`} title={label}>{bar}</span>
}
