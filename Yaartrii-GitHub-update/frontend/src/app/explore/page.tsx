import ExploreContent from "@/components/explore-content";
import { getDestinations } from "@/lib/destination-service";

export default async function ExplorePage() {
  return <ExploreContent destinations={await getDestinations()} />;
}
