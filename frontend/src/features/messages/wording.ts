import type { MatchKind, NarrativeLabelDto, PostGroupDto } from '../../dtos/group.dto';

export const MATCH_TEXT: Record<MatchKind, { label: string; explanation: string }> = {
  forward: {
    label: 'Forwarded',
    explanation: 'Forwarded in Telegram from the same original post.',
  },
  exact: {
    label: 'Same text',
    explanation: 'Word for word, ignoring links, emoji and signatures.',
  },
  near: { label: 'Edited copy', explanation: 'Most of the wording is the same.' },
  reworded: {
    label: 'Same story, other words',
    explanation: 'Different wording or language, but the content is very close.',
  },
};

export function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds} sec`;
  if (seconds < 90 * 60) return `${Math.round(seconds / 60)} min`;
  if (seconds < 36 * 3600) return `${Math.round(seconds / 3600)} h`;
  return `${Math.round(seconds / 86400)} days`;
}

export function labelText(label: NarrativeLabelDto): string {
  if (label.status === 'possible_narrative') return `Possible disinformation: ${label.narrative}`;
  return label.status === 'no_narrative' ? 'Nothing suspicious found' : 'Not checked';
}

export function plural(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? '' : 's'}`;
}

export function isFlagged(group: PostGroupDto): boolean {
  return group.label.status === 'possible_narrative';
}
