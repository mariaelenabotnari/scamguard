import { Badge, type BadgeVariant } from '../../../components/ui';
import type { ChannelRiskDto, RiskBand } from '../../../dtos/channel.dto';

const BANDS: Record<RiskBand, { variant: BadgeVariant; label: string }> = {
  high: { variant: 'high', label: 'High risk' },
  medium: { variant: 'medium', label: 'Medium risk' },
  low: { variant: 'low', label: 'Low risk' },
  unknown: { variant: 'neutral', label: 'No risk level yet' },
};

export function RiskBadge({ risk }: { risk: ChannelRiskDto }) {
  const { variant, label } = BANDS[risk.band];
  return (
    <Badge variant={variant} title={risk.summary}>
      {label}
    </Badge>
  );
}
