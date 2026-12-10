// UI of the reference slice: create form + list. The pattern to copy for a new module.

import { type FormEvent, type ReactNode, useState } from "react";
import { toast } from "sonner";
import { ApiErrorDetails } from "@/api/api-error-details.tsx";
import {
  type CategoryKind,
  CategoryKindSchema,
  CreateCategoryRequestSchema,
} from "@/api/generated/contracts.ts";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx";
import { Badge } from "@/components/ui/badge.tsx";
import { Button } from "@/components/ui/button.tsx";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card.tsx";
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field.tsx";
import { Input } from "@/components/ui/input.tsx";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select.tsx";
import { Skeleton } from "@/components/ui/skeleton.tsx";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table.tsx";
import { formatDateTime } from "@/lib/format.ts";
import { useCategories, useCreateCategory } from "./use-categories.ts";

const KIND_LABELS = {
  income: "Cash in",
  expense: "Cash out",
} as const satisfies Record<CategoryKind, string>;

function CreateCategoryForm(): ReactNode {
  const createCategory = useCreateCategory();
  const [name, setName] = useState("");
  const [kind, setKind] = useState<CategoryKind>("expense");
  const [nameError, setNameError] = useState<string | undefined>(undefined);

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    const parsed = CreateCategoryRequestSchema.safeParse({ name, kind });
    if (!parsed.success) {
      setNameError("Name is required (80 characters at most).");
      return;
    }
    setNameError(undefined);
    createCategory.mutate(parsed.data, {
      onSuccess: (category) => {
        setName("");
        toast.success(`Category "${category.name}" created.`);
      },
    });
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <FieldGroup>
        <Field data-invalid={nameError !== undefined}>
          <FieldLabel htmlFor="category-name">Name</FieldLabel>
          <Input
            id="category-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            aria-invalid={nameError !== undefined}
            placeholder="Rent, Salaries, Sales…"
          />
          {nameError === undefined ? null : <FieldError>{nameError}</FieldError>}
        </Field>
        <Field>
          <FieldLabel htmlFor="category-kind">Type</FieldLabel>
          <Select
            value={kind}
            onValueChange={(value) => {
              const parsed = CategoryKindSchema.safeParse(value);
              if (parsed.success) {
                setKind(parsed.data);
              }
            }}
          >
            <SelectTrigger id="category-kind">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {CategoryKindSchema.options.map((option) => (
                <SelectItem key={option} value={option}>
                  {KIND_LABELS[option]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </Field>
        {createCategory.error === null ? null : (
          <Alert variant="destructive">
            <AlertTitle>Could not create the category</AlertTitle>
            <AlertDescription>
              <ApiErrorDetails error={createCategory.error} />
            </AlertDescription>
          </Alert>
        )}
        <Button type="submit" disabled={createCategory.isPending}>
          {createCategory.isPending ? "Creating…" : "Create category"}
        </Button>
      </FieldGroup>
    </form>
  );
}

function CategoryList(): ReactNode {
  const categories = useCategories();

  if (categories.isPending) {
    return <Skeleton className="h-24 w-full" />;
  }
  if (categories.isError) {
    return (
      <Alert variant="destructive">
        <AlertTitle>Could not load the categories</AlertTitle>
        <AlertDescription>
          <ApiErrorDetails error={categories.error} />
        </AlertDescription>
      </Alert>
    );
  }
  if (categories.data.length === 0) {
    return <p className="text-muted-foreground text-sm">No categories yet.</p>;
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Name</TableHead>
          <TableHead>Type</TableHead>
          <TableHead>Created</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {categories.data.map((category) => (
          <TableRow key={category.id}>
            <TableCell className="font-medium">{category.name}</TableCell>
            <TableCell>
              <Badge variant={category.kind === "income" ? "default" : "secondary"}>
                {KIND_LABELS[category.kind]}
              </Badge>
            </TableCell>
            <TableCell>{formatDateTime(category.createdAt)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export function CategoriesPage(): ReactNode {
  return (
    <div className="grid gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
      <Card>
        <CardHeader>
          <CardTitle>New category</CardTitle>
          <CardDescription>Classify your cash flows.</CardDescription>
        </CardHeader>
        <CardContent>
          <CreateCategoryForm />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Categories</CardTitle>
        </CardHeader>
        <CardContent>
          <CategoryList />
        </CardContent>
      </Card>
    </div>
  );
}
