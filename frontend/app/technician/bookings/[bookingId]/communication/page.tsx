import { BookingConversation } from '@/features/communication/BookingConversation';
export default async function Conversation({ params }: { params: Promise<{ bookingId: string }> }) {
  const { bookingId } = await params;
  return <BookingConversation bookingId={bookingId} technician />;
}
