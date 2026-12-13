import LegalPage from './LegalPage';

const SECTIONS = [
  ['Using the site', 'Give accurate account details and keep your password private. You are responsible for activity on your account.'],
  ['Orders and prices', 'Prices are in Indian Rupees. An online order is confirmed once payment is received; a cash on delivery order is confirmed when it is placed. An order can be cancelled if an item turns out to be unavailable.'],
  ['Cancellations and returns', 'You can cancel an order before it is packed. After delivery you can contact us to request a return.'],
  ['Sellers', 'Items are sold by independent sellers, who are responsible for describing them correctly and shipping them on time.'],
  ['Safety', 'Performance parts can affect how a motorcycle handles and whether it is road legal. Have them fitted by a qualified mechanic and check local rules.'],
];

export default function Terms() {
  return <LegalPage title="Terms of Service" sections={SECTIONS} />;
}
