import { Badge } from '../../../components/ui';
import type { NarrativeLabelDto } from '../../../dtos/group.dto';
import { labelText } from '../wording';

const TITLES: Record<NarrativeLabelDto['status'], string> = {
  possible_narrative:
    'The model found it similar to known disinformation narratives. It is right about two times out of three, so check it yourself.',
  no_narrative: 'The model found no similarity to known disinformation narratives.',
  not_checked: 'No narrative model is installed on the server.',
};

export function NarrativeBadge({ label }: { label: NarrativeLabelDto }) {
  const isFlagged = label.status === 'possible_narrative';
  return (
    <Badge
      variant={isFlagged ? 'high' : 'neutral'}
      icon={isFlagged ? 'triangle-exclamation' : undefined}
      title={TITLES[label.status]}
    >
      {labelText(label)}
    </Badge>
  );
}
