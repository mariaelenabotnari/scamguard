import { useState } from 'react';
import { Button } from '../../../components/ui';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { GroupCard } from './GroupCard';

const PAGE = 20;

export function GroupList({ groups }: { groups: readonly PostGroupDto[] }) {
  const [visible, setVisible] = useState(PAGE);
  return (
    <div className="space-y-4">
      {groups.slice(0, visible).map((group) => (
        <GroupCard key={group.id} group={group} />
      ))}
      {groups.length > visible ? (
        <div className="text-center">
          <Button variant="outline" size="sm" onClick={() => setVisible((n) => n + PAGE)}>
            Show more ({groups.length - visible} left)
          </Button>
        </div>
      ) : null}
    </div>
  );
}
