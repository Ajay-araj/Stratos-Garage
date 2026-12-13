import api from './api';

const CHECKOUT_SCRIPT = 'https://checkout.razorpay.com/v1/checkout.js';

function loadRazorpay() {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = CHECKOUT_SCRIPT;
    script.onload = resolve;
    script.onerror = () => {
      script.remove();
      reject(new Error('Could not load Razorpay. Check your connection or ad blocker.'));
    };
    document.body.appendChild(script);
  });
}

export const getPaymentConfig = () => api.get('payments/config/').then((res) => res.data);

/**
 * Pay for an existing order in the Razorpay popup.
 * Resolves true when the backend has verified the payment, false when the buyer closed it.
 */
export async function payWithRazorpay(order, user) {
  const [{ data }] = await Promise.all([
    api.post('payments/initiate/', { order_id: order.id, payment_gateway: 'razorpay' }),
    loadRazorpay(),
  ]);

  return new Promise((resolve, reject) => {
    new window.Razorpay({
      key: data.razorpay_key_id,
      order_id: data.gateway_order_id,
      amount: data.amount_paise,
      currency: data.currency,
      name: 'Stratos Garage',
      description: `Order ${order.order_number}`,
      prefill: {
        name: order.shipping_name,
        email: user?.email,
        contact: order.shipping_phone,
      },
      theme: { color: '#000000' },
      handler: (result) => {
        api
          .post('payments/verify/', {
            gateway_order_id: result.razorpay_order_id,
            gateway_payment_id: result.razorpay_payment_id,
            gateway_signature: result.razorpay_signature,
          })
          .then(() => resolve(true), reject);
      },
      modal: { ondismiss: () => resolve(false) },
    }).open();
  });
}
