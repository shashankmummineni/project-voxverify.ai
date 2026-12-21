import { redirect } from 'next/navigation';

export default async function VerifyRedirect({
  searchParams,
}: {
  searchParams: Promise<{ mode?: string }>;
}) {
  const sp = await searchParams;
  const mode = sp?.mode;
  if (mode === 'voice' || mode === 'video' || mode === 'multimodal') {
    redirect(`/dashboard/${mode}`);
  }
  redirect('/dashboard/video');
}
