// Every TanStack Query key of the app, in one place: a mutation in one module can change a list
// shown by another (a new record changes a total, a status change moves a count), and its
// `onSuccess` must invalidate each of those keys. Reading them here shows who depends on what.

export const queryKeys = {
  categories: ["categories"],
} as const;
