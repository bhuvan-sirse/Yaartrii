import { destinations, type Destination } from "./data";

export type DestinationFilters = {
  query?: string;
  category?: string;
  district?: string;
  sort?: "name" | "district";
};

export async function getDestinations(filters: DestinationFilters = {}): Promise<Destination[]> {
  const normalizedQuery = filters.query?.trim().toLowerCase() ?? "";
  let result = destinations.filter((destination) => {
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
  return destinations.find((destination) => destination.slug === slug);
}

export async function getRelatedDestinations(destination: Destination, limit = 3): Promise<Destination[]> {
  return destinations
    .filter((item) => item.slug !== destination.slug)
    .sort((a, b) => Number(b.category === destination.category) - Number(a.category === destination.category))
    .slice(0, limit);
}
