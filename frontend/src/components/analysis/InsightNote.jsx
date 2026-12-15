import { cn } from '../../utils/cn'

export function insightSourceLabel(source) {
  if (source === 'gemini') return { title: 'Gemini explanation', note: 'Generated from the metrics above. Check it against the evidence.' }
  return { title: 'Rule-based explanation', note: 'Written from fixed templates and thresholds. No language model involved.' }
}

/** A zone's narrative explanation, labelled with where the words came from. */
export default function InsightNote({ text, source, className }) {
  const meta = insightSourceLabel(source)
  return (
    <figure className={cn('border-l-2 border-ink pl-4', className)}>
      <figcaption className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="text-sm font-medium text-ink">{meta.title}</span>
        <span className="text-xs text-ink-3">{meta.note}</span>
      </figcaption>
      <blockquote className="mt-2 text-[15px] leading-relaxed text-ink-2">{text}</blockquote>
    </figure>
  )
}
