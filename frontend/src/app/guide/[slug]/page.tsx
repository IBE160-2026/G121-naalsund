// `/guide/{slug}`: one static page per slug in `GUIDE_STEPS`; any other slug is the Epic 1
// not-found view (HTTP 404), never an empty step.
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { GUIDE_STEPS, GuideStepPage, guideStepNumber, isGuideStep } from "@/modules/guide";

type Params = { params: Promise<{ slug: string }> };

// The step is chosen from `params` (outside a Suspense boundary), which Next's dev-only
// instant-navigation check reports as an error on client navigation. The six steps are still
// prerendered by `generateStaticParams`; this only lets a navigation block on the tiny page.
export const instant = false;

export function generateStaticParams(): Array<{ slug: string }> {
  return GUIDE_STEPS.map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { slug } = await params;
  if (!isGuideStep(slug)) return { title: "Not found · AIcoach" };
  return { title: `Step ${guideStepNumber(slug)} · Filming guide · AIcoach` };
}

export default async function GuideStepRoute({ params }: Params) {
  const { slug } = await params;
  if (!isGuideStep(slug)) notFound();
  return <GuideStepPage slug={slug} />;
}
