import { BookOpen } from "lucide-react";

export default function KnowledgePage() {
  return (
    <div className="page">
      <h1>Knowledge Base</h1>
      <div className="panel">
        <BookOpen className="mb-4" size={24} />
        <h2 className="font-semibold">Document library</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          PDF uploads and document search are not available yet.
        </p>
      </div>
    </div>
  );
}
