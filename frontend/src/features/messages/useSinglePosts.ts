import { keepPreviousData, useQuery } from '@tanstack/react-query';
import type { SinglePostFilterDto } from '../../dtos/group.dto';
import { groupService } from '../../services/group.service';

const REFRESH_WHILE_CHECKING_MS = 15_000;

/** Posts nobody repeated; loads again while the server is still checking some of them. */
export function useSinglePosts(filter: SinglePostFilterDto) {
  return useQuery({
    queryKey: ['single-posts', filter],
    queryFn: () => groupService.singlePosts(filter),
    placeholderData: keepPreviousData,
    refetchInterval: ({ state }) =>
      state.data?.checking && state.data.unchecked > 0 ? REFRESH_WHILE_CHECKING_MS : false,
  });
}
