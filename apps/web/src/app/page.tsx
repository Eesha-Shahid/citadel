import { ApiStatus } from "@/components/api-status";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-3 p-8">
      <h1 className="text-4xl font-semibold">Citadel</h1>
      <p className="opacity-80">Answers grounded in your documents, with sources.</p>
      <ApiStatus />
    </main>
  );
}
