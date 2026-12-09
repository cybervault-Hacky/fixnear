"""Phase15 PriceLock breakdown, pricing-rule, and invoice contracts.

This module is import-safe from ``app.schemas.booking_management`` (the
dependency runs one way only). All amounts are integer paise. Invoices are
internal FixNear service records; nothing here claims GST registration or
legally compliant tax-invoice status.
"""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Display line categories: the five technician-authored Phase 4 categories plus
# the server-managed platform categories introduced by Phase 15.
QuoteLineTypeDisplay = Literal[
    "inspection",
    "labour",
    "part",
    "additional_fee",
    "tax",
    "platform_fee",
    "discount",
    "wallet_credit",
]
QuoteLineSource = Literal["technician", "platform"]
PriceState = Literal["no_quote", "estimated_quote", "confirmed_quote"]
FinalPayableState = Literal["quote_required", "estimated", "confirmed"]
PricingRuleKey = Literal["platform_fee", "tax", "discount"]
InvoiceStatus = Literal["issued", "partially_credited", "fully_credited"]

MAX_PAISE = 1_000_000_000_000

INVOICE_TAX_DISCLAIMER = (
    "Internal FixNear service record. FixNear has not configured verified tax "
    "registration details in this build, so this is not a GST tax invoice and "
    "no GST compliance is claimed."
)
PARTS_SELLER_DISCLAIMER = (
    "Spare parts are supplied and sold by the assigned technician. FixNear "
    "does not manufacture, purchase, own, stock, or sell parts inventory and "
    "is never the seller of technician-owned parts."
)


class PriceBreakdownLine(BaseModel):
    id: UUID
    position: int
    line_type: QuoteLineTypeDisplay
    line_source: QuoteLineSource
    description: str
    quantity: int
    unit_amount_paise: int
    line_total_paise: int
    seller_user_id: UUID | None = None
    seller_name: str | None = None
    warranty_note: str | None = None
    return_note: str | None = None
    availability_note: str | None = None


class PriceBreakdownSection(BaseModel):
    key: str
    label: str
    total_paise: int
    lines: list[PriceBreakdownLine]


class BasePriceReference(BaseModel):
    is_configured: bool
    amount_paise: int | None = None
    note: str


class BreakdownQuoteSummary(BaseModel):
    id: UUID
    version: int
    status: str
    is_current: bool
    is_expired: bool
    currency: str
    total_paise: int
    revision_reason: str | None = None
    issued_at: datetime
    expires_at: datetime
    created_by_user_id: UUID
    decision_by_user_id: UUID | None = None
    decided_at: datetime | None = None


class BreakdownQuote(BaseModel):
    id: UUID
    version: int
    status: str
    is_current: bool
    is_expired: bool
    currency: str
    total_paise: int
    revision_reason: str | None = None
    technician_notes: str | None = None
    issued_at: datetime
    expires_at: datetime
    sections: list[PriceBreakdownSection]
    discounts_and_credits_paise: int


class AcceptedQuoteReference(BaseModel):
    id: UUID
    version: int
    total_paise: int
    currency: str
    decision_by_user_id: UUID | None = None
    decided_at: datetime | None = None


class PriceBreakdownResponse(BaseModel):
    booking_id: UUID
    booking_reference: str
    currency: str
    generated_at: datetime
    price_state: PriceState
    base_price: BasePriceReference
    current_quote: BreakdownQuote | None = None
    final_payable_paise: int | None = None
    final_payable_state: FinalPayableState
    final_payable_note: str
    accepted_quote: AcceptedQuoteReference | None = None
    quote_history: list[BreakdownQuoteSummary]
    platform_policies_note: str
    disclosures: list[str]


class PricingRuleResponse(BaseModel):
    id: UUID
    rule_key: PricingRuleKey
    is_enabled: bool
    config: dict
    legal_basis_note: str | None = None
    created_by_user_id: UUID | None = None
    updated_by_user_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class PricingRuleUpdateRequest(BaseModel):
    """Admin pricing-rule change; ``rule_key`` comes from the URL path.

    Per-rule combination rules (fee amount vs tax rate vs the permanently
    reserved discount policy, and the tax legal-basis requirement) are enforced
    in the pricing service, which knows the addressed rule.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    is_enabled: bool
    reason: Annotated[str, Field(min_length=10, max_length=1000)]
    amount_paise: Annotated[int, Field(ge=1, le=MAX_PAISE)] | None = None
    rate_bps: Annotated[int, Field(ge=1, le=10_000)] | None = None
    legal_basis_note: Annotated[str, Field(min_length=20, max_length=500)] | None = None


class ServiceBasePriceResponse(BaseModel):
    service_id: UUID
    service_slug: str
    service_title: str
    base_price_paise: int
    is_active: bool
    updated_by_user_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class ServiceBasePriceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    base_price_paise: Annotated[int, Field(ge=0, le=MAX_PAISE)] | None = None
    is_active: bool | None = None
    reason: Annotated[str, Field(min_length=10, max_length=1000)]

    @model_validator(mode="after")
    def require_a_change(self):
        if self.base_price_paise is None and self.is_active is None:
            raise ValueError(
                "Provide a base price, an activation state, or both."
            )
        return self


class PricingAuditEventResponse(BaseModel):
    id: UUID
    entity_type: str
    entity_key: str
    action: str
    old_state: dict | None = None
    new_state: dict | None = None
    reason: str
    actor_user_id: UUID | None = None
    created_at: datetime


class PricingOverviewResponse(BaseModel):
    rules: list[PricingRuleResponse]
    service_base_prices: list[ServiceBasePriceResponse]
    audit_events: list[PricingAuditEventResponse]
    audit_total: int


class BookingInvoiceLineResponse(BaseModel):
    id: UUID
    position: int
    line_type: QuoteLineTypeDisplay
    line_source: QuoteLineSource
    description: str
    quantity: int
    unit_amount_paise: int
    line_total_paise: int
    seller_user_id: UUID | None = None
    seller_name_snapshot: str | None = None
    warranty_note: str | None = None
    return_note: str | None = None
    availability_note: str | None = None


class BookingInvoiceCreditNoteResponse(BaseModel):
    id: UUID
    credit_number: str
    amount_paise: int
    reason: str
    created_by_user_id: UUID
    created_at: datetime


class BookingInvoiceResponse(BaseModel):
    id: UUID
    invoice_number: str
    booking_id: UUID
    quote_id: UUID
    quote_version: int
    currency: str
    subtotal_paise: int
    platform_fee_paise: int
    tax_paise: int
    discount_paise: int
    total_paise: int
    credited_paise: int
    net_payable_paise: int
    customer_name_snapshot: str | None = None
    technician_user_id: UUID | None = None
    technician_name_snapshot: str | None = None
    service_slug_snapshot: str
    service_title_snapshot: str
    status: InvoiceStatus
    issued_at: datetime
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    lines: list[BookingInvoiceLineResponse]
    credit_notes: list[BookingInvoiceCreditNoteResponse]
    tax_disclaimer: str = INVOICE_TAX_DISCLAIMER
    parts_seller_disclaimer: str = PARTS_SELLER_DISCLAIMER


class AdminInvoiceSummaryResponse(BaseModel):
    id: UUID
    invoice_number: str
    booking_id: UUID
    quote_id: UUID
    quote_version: int
    currency: str
    total_paise: int
    credited_paise: int
    net_payable_paise: int
    customer_name_snapshot: str | None = None
    technician_name_snapshot: str | None = None
    service_title_snapshot: str
    status: InvoiceStatus
    issued_at: datetime


class AdminInvoiceListResponse(BaseModel):
    items: list[AdminInvoiceSummaryResponse]
    total: int


class InvoiceCreditNoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    amount_paise: Annotated[int, Field(ge=1, le=MAX_PAISE)]
    reason: Annotated[str, Field(min_length=10, max_length=1000)]