from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Batch:
    reference: str
    label: str
    channel: str
    state: str
    owner: str
    records: int
    artifact: str
    window_ref: str
    control_profile: str

    def listing(self):
        return {
            "batch_ref": self.reference,
            "label": self.label,
            "channel": self.channel,
            "state": self.state,
            "owner": self.owner,
            "records": self.records,
            "window_ref": self.window_ref,
            "control_profile": self.control_profile,
        }


BATCHES = (
    Batch(
        reference="JRN-2610-081",
        label="Розничные возвраты · октябрь",
        channel="partner",
        state="ready",
        owner="Партнёрская сеть",
        records=183,
        artifact="retail-returns.json",
        window_ref="WIN-2610-17",
        control_profile="partner-ledger",
    ),
    Batch(
        reference="JRN-2610-082",
        label="Платёжные корректировки · сектор B",
        channel="partner",
        state="ready",
        owner="Партнёрская сеть",
        records=94,
        artifact="sector-b-adjustments.json",
        window_ref="WIN-2610-18",
        control_profile="partner-ledger",
    ),
    Batch(
        reference="JRN-2610-083",
        label="Контрольная выборка · суточный цикл",
        channel="partner",
        state="review",
        owner="Партнёрская сеть",
        records=48,
        artifact="daily-control.json",
        window_ref="WIN-2610-19",
        control_profile="review-pending",
    ),
    Batch(
        reference="JRN-2610-084",
        label="Закрытие корреспондентского окна",
        channel="operations",
        state="sealed",
        owner="Внутренний контроль",
        records=17,
        artifact="handover.json",
        window_ref="WIN-2610-17",
        control_profile="internal-close",
    ),
)

INDEX = {batch.reference: batch for batch in BATCHES}


def lookup(reference: str) -> Optional[Batch]:
    return INDEX.get(reference)


def listings():
    return [batch.listing() for batch in BATCHES]
