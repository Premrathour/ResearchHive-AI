import { Button } from "@/components/ui/button";

export function LoadError({
  error,
  retry,
}: {
  error: Error;
  retry: () => void;
}) {
  return (
    <div
      role="alert"
      className="panel flex flex-wrap items-center justify-between gap-3 text-sm"
    >
      <p>{error.message}</p>
      <Button variant="outline" onClick={retry}>
        Try again
      </Button>
    </div>
  );
}
