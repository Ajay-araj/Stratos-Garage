import LegalPage from './LegalPage';

const SECTIONS = [
  ['What we store', 'Your name, email address, phone number, delivery addresses, orders, wishlist and reviews.'],
  ['Why we store it', 'To run your account, deliver your orders, send order and security emails, and answer your messages.'],
  ['Who receives it', 'The seller of an item you order sees your delivery details. Online payments are handled by Razorpay; we never see or store your card or UPI details. Our hosting and email providers process data on our behalf.'],
  ['In your browser', 'We keep your sign-in and cart count in local storage so that you stay logged in. We do not use advertising trackers.'],
  ['Your choices', 'Use the contact page to ask for a copy of your data or to have your account deleted.'],
];

export default function Privacy() {
  return <LegalPage title="Privacy Policy" sections={SECTIONS} />;
}
