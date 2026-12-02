// English source copy kept together for the future localization layer. No preference is changed.
export const customerCopy = {
  eyebrow: 'Your customer home',
  headline: 'Home care, with a clearer view.',
  description: 'Your requests, household records and next steps, together in one private place.',
  book: 'Book a Service',
  quickActions: 'What would you like to do?',
  upcoming: 'Upcoming requests',
  active: 'Active requests',
  completed: 'Recently completed',
  requestNote:
    'Preferred windows are requests, not confirmed appointments. Assignment and acceptance are tracked in each booking.',
  emptyBookings: 'No bookings in this section yet.',
  home: 'My Home / HomePassport',
  emptyHome:
    'No appliances registered yet. Add your own appliance in HomePassport to begin a real household record.',
  warranties: 'Warranty overview',
  emptyWarranties:
    'No warranty records to show. A completed service does not automatically include a warranty.',
  history: 'Recent service activity',
  emptyHistory: 'No service history recorded for your active appliances yet.',
  account: 'Your account',
} as const;

export const customerActions = [
  {
    title: 'Book a Service',
    href: '/services',
    description: 'Choose a published service and send a request.',
  },
  {
    title: 'My Bookings',
    href: '/bookings',
    description: 'Review your requests and recorded next steps.',
  },
  {
    title: 'My Home / HomePassport',
    href: '/dashboard/homepassport',
    description: 'Manage your registered appliances.',
  },
  {
    title: 'Service History',
    href: '/dashboard/history',
    description: 'Review completed work and recorded history.',
  },
  {
    title: 'Warranties',
    href: '/dashboard/warranties',
    description: 'Read recorded coverage and expiry dates.',
  },
  {
    title: 'Account Settings',
    href: '/dashboard/account',
    description: 'Review your account and password-recovery options.',
  },
  {
    title: 'Help & Support',
    href: '/dashboard/support',
    description: 'Open or follow a support request.',
  },
] as const;
