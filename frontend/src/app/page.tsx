import { Footer } from "@/components/footer";
import { Header } from "@/components/header";
import { HiddenGems, PlacesCarousel } from "@/components/home-sections";
import { HomeHero } from "@/components/home-hero";

export default function Home() {
  return (
    <main className="md:ml-17">
      <div className="relative">
        <Header />
        <HomeHero />
      </div>
      <PlacesCarousel />
      <HiddenGems />
      <Footer />
    </main>
  );
}
