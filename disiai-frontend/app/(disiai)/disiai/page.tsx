import type { Metadata } from "next";
import { RoutingDemo } from "@/components/disiai/routing-demo";

export const metadata: Metadata = {
  title: "DISIAI Routing Demo",
};

export default function Page() {
  return <RoutingDemo />;
}
