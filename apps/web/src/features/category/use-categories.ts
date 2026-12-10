import {
  type UseMutationResult,
  type UseQueryResult,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useApi } from "@/api/api-context.tsx";
import type { CategoryDto, CreateCategoryRequest } from "@/api/generated/contracts.ts";
import { queryKeys } from "@/api/query-keys.ts";

export function useCategories(): UseQueryResult<readonly CategoryDto[]> {
  const api = useApi();
  return useQuery({ queryKey: queryKeys.categories, queryFn: () => api.listCategories() });
}

export function useCreateCategory(): UseMutationResult<CategoryDto, Error, CreateCategoryRequest> {
  const api = useApi();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateCategoryRequest) => api.createCategory(input),
    // Invalidate every key whose data a new category changes (see query-keys.ts).
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.categories }),
  });
}
