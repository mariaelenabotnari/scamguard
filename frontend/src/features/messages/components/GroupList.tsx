import { PagedList } from '../../../components/PagedList';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { GroupCard } from './GroupCard';

const PER_PAGE = 8;

export function GroupList({ groups }: { groups: readonly PostGroupDto[] }) {
  return (
    <PagedList items={groups} perPage={PER_PAGE}>
      {(visible) => visible.map((group) => <GroupCard key={group.id} group={group} />)}
    </PagedList>
  );
}
