import { Badge, type BadgeVariant } from '../../../components/ui';
import type { ChannelRiskDto, RiskBand } from '../../../dtos/channel.dto';

const BANDS: Record<RiskBand, { variant: BadgeVariant; label: string }> = {
  high: { variant: 'high', label: 'High' },
  medium: { variant: 'medium', label: 'Medium' },
  low: { variant: 'low', label: 'Low' },
  unknown: { variant: 'neutral', label: 'Not scored' },
};

export function RiskBadge({ risk }: { risk: ChannelRiskDto }) {
  const { variant, label } = BANDS[risk.band];
  return (
    <Badge variant={variant} title={risk.summary}>
      {risk.band === 'unknown' ? label : `${label} ${risk.score}`}
    </Badge>
  );
}
