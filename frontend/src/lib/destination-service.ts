import { destinations, type Destination } from "./data";

async function loadGuide(): Promise<Destination[]> {
  "use cache";
  if (process.env.VERCEL) return destinations;
  const base = process.env.CATALOGUE_URL || "http://127.0.0.1:8000";
  const response = await fetch(base + "/api/guide?limit=120");
  if (!response.ok) throw new Error("Could not load destination guide");
  return (await response.json()).items;
}

export type DestinationFilters = {
  query?: string;
  category?: string;
  district?: string;
  sort?: "name" | "district";
};

export async function getDestinations(filters: DestinationFilters = {}): Promise<Destination[]> {
  const normalizedQuery = filters.query?.trim().toLowerCase() ?? "";
  let result = (await loadGuide()).filter((destination) => {
    const searchable = [destination.name, destination.district, destination.category, destination.description, ...destination.attractions].join(" ").toLowerCase();
    return (!normalizedQuery || searchable.includes(normalizedQuery))
      && (!filters.category || filters.category === "All" || destination.category === filters.category)
      && (!filters.district || filters.district === "All" || destination.district === filters.district);
  });

  if (filters.sort === "name") result = [...result].sort((a, b) => a.name.localeCompare(b.name));
  if (filters.sort === "district") result = [...result].sort((a, b) => a.district.localeCompare(b.district) || a.name.localeCompare(b.name));
  return result;
}

export async function getDestinationBySlug(slug: string): Promise<Destination | undefined> {
  return (await loadGuide()).find((destination) => destination.slug === slug);
}

export async function getRelatedDestinations(destination: Destination, limit = 3): Promise<Destination[]> {
  return (await loadGuide())
    .filter((item) => item.slug !== destination.slug)
    .sort((a, b) => Number(b.category === destination.category) - Number(a.category === destination.category))
    .slice(0, limit);
}


