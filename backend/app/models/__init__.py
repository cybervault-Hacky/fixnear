"""Application database models."""

from app.models.booking_location_sharing import BookingLocationSharing
from app.models.booking_pricing import (
    ALL_QUOTE_LINE_TYPES as ALL_QUOTE_LINE_TYPES,
    INVOICE_STATUSES as INVOICE_STATUSES,
    PLATFORM_LINE_TYPES as PLATFORM_LINE_TYPES,
    RESERVED_LINE_TYPES as RESERVED_LINE_TYPES,
    TECHNICIAN_LINE_TYPES as TECHNICIAN_LINE_TYPES,
    BookingInvoice as BookingInvoice,
    BookingInvoiceCreditNote as BookingInvoiceCreditNote,
    BookingInvoiceLine as BookingInvoiceLine,
    InvoiceNumberSequence as InvoiceNumberSequence,
    PricingRule as PricingRule,
    PricingRuleAuditEvent as PricingRuleAuditEvent,
    ServiceBasePrice as ServiceBasePrice,
)
from app.models.booking_management import (
    Booking,
    BookingAttachment,
    BookingCompletion,
    BookingCompletionEvidence,
    BookingEvent,
    BookingIssueReport,
    BookingLocationAccessEvent,
    BookingProgressEvidence,
    BookingProgressUpdate,
    BookingQuote,
    BookingQuoteLineItem,
    BookingReschedule,
    BookingVisit,
    CustomerAddress,
    MutationIdempotency,
)
from app.models.homepassport import (
    APPLIANCE_CATEGORIES,
    CLAIM_STATUSES,
    DOCUMENT_TYPES,
    REMINDER_TYPES,
    SERVICE_HISTORY_SOURCES,
    VERIFICATION_STATUSES,
    WARRANTY_TYPES,
    Appliance,
    ApplianceDocument,
    ApplianceServiceHistory,
    HomePassportAuditEvent,
    MaintenanceReminder,
    ReplacedPart,
    WarrantyClaim,
    WarrantyClaimHistory,
    WarrantyRecord,
)
from app.models.marketplace import RefundReviewRequest
from app.models.mock_webhook import MockWebhookEvent
from app.models.notification_delivery import (
    NotificationDelivery,
    NotificationDeliveryAttempt,
)
from app.models.notifications import InAppNotification, NotificationPreference
from app.models.operations import (
    OperationsAuditEvent,
    Review,
    ReviewReport,
    SupportInternalNote,
    SupportMessage,
    SupportTicket,
    SupportTicketEvent,
)
from app.models.payment_attempt import SimulatedPaymentAttempt
from app.models.payment_intent import SimulatedPaymentIntent
from app.models.service_catalog import (
    Service,
    ServiceCatalogAuditEvent,
    ServiceCategory,
)
from app.models.simulated_ledger import (
    SimulatedAccount,
    SimulatedJournal,
    SimulatedLedgerEntry,
)
from app.models.technician_management import (
    TechnicianAvailabilityPreference,
    TechnicianCoverageArea,
    TechnicianSkill,
    TechnicianVerificationReview,
)
from app.models.user_management import (
    AppUser,
    AuthSessionRevocation,
    CustomerProfile,
    Role,
    TechnicianProfile,
    UserAuditEvent,
    UserRole,
)

__all__ = [
    'APPLIANCE_CATEGORIES',
    'CLAIM_STATUSES',
    'DOCUMENT_TYPES',
    'REMINDER_TYPES',
    'SERVICE_HISTORY_SOURCES',
    'VERIFICATION_STATUSES',
    'WARRANTY_TYPES',
    'AppUser',
    'AuthSessionRevocation',
    'Appliance',
    'ApplianceDocument',
    'ApplianceServiceHistory',
    'Booking',
    'BookingAttachment',
    'BookingCompletion',
    'BookingCompletionEvidence',
    'BookingEvent',
    'BookingIssueReport',
    'BookingLocationAccessEvent',
    'BookingLocationSharing',
    'BookingProgressEvidence',
    'BookingProgressUpdate',
    'BookingQuote',
    'BookingQuoteLineItem',
    'BookingReschedule',
    'BookingVisit',
    'CustomerAddress',
    'CustomerProfile',
    'HomePassportAuditEvent',
    'InAppNotification',
    'MaintenanceReminder',
    'MockWebhookEvent',
    'MutationIdempotency',
    "NotificationDelivery",
    "NotificationDeliveryAttempt",
    'NotificationPreference',
    'OperationsAuditEvent',
    "RefundReviewRequest",
    'ReplacedPart',
    'Review',
    'ReviewReport',
    'Role',
    'Service',
    'ServiceCatalogAuditEvent',
    'ServiceCategory',
    'SimulatedAccount',
    'SimulatedJournal',
    'SimulatedLedgerEntry',
    'SimulatedPaymentAttempt',
    'SimulatedPaymentIntent',
    'SupportInternalNote',
    'SupportMessage',
    'SupportTicket',
    'SupportTicketEvent',
    'TechnicianAvailabilityPreference',
    'TechnicianCoverageArea',
    'TechnicianProfile',
    'TechnicianSkill',
    'TechnicianVerificationReview',
    'UserAuditEvent',
    'UserRole',
    'WarrantyClaim',
    'WarrantyClaimHistory',
    'WarrantyRecord',
]

from app.models.booking_matching import BookingMatching as BookingMatching, BookingMatchOffer as BookingMatchOffer
from app.models.household import HouseholdProfile as HouseholdProfile

from app.models.household import WarrantyRevision as WarrantyRevision

from app.models.technician_jobs import TechnicianJobReport as TechnicianJobReport

from app.models.technician_presence import TechnicianPresence as TechnicianPresence

from app.models.booking_communication import BookingMessage as BookingMessage
from app.models.booking_communication import CommunicationReport as CommunicationReport
