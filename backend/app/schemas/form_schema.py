"""Cấu trúc chuẩn hóa của một Google Form sau khi bóc tách `FB_PUBLIC_LOAD_DATA_`."""

from __future__ import annotations

from enum import IntEnum, StrEnum

from pydantic import BaseModel, ConfigDict, Field

OTHER_OPTION_VALUE = "__other_option__"

# Mã điều hướng đã xác nhận trên form thật (dev-notes CONF-001) — KHÁC Mục 5.1.C của spec:
#   -2 = "Tiếp tục đến phần tiếp theo" (mặc định khi bật rẽ nhánh), -3 = "Gửi biểu mẫu".
#   -1 chưa gặp trên form thật (có thể là "Quay lại phần 1"); tạm coi như sang trang tiếp.
JUMP_UNCONFIRMED = -1
JUMP_NEXT_PAGE = -2
JUMP_SUBMIT = -3


class QuestionType(IntEnum):
    SHORT_ANSWER = 0
    PARAGRAPH = 1
    MULTIPLE_CHOICE = 2
    DROPDOWN = 3
    CHECKBOX = 4
    LINEAR_SCALE = 5
    GRID = 7
    DATE = 9
    TIME = 10
    RATING = 18  # câu "Đánh giá" (sao / tim / ngón cái), gửi giá trị "1".."N" như thang đo (BUG-017)


PAGE_BREAK_TYPE_ID = 8

QUESTION_TYPE_NAMES: dict[int, str] = {
    QuestionType.SHORT_ANSWER: "SHORT_ANSWER",
    QuestionType.PARAGRAPH: "PARAGRAPH",
    QuestionType.MULTIPLE_CHOICE: "MULTIPLE_CHOICE",
    QuestionType.DROPDOWN: "DROPDOWN",
    QuestionType.CHECKBOX: "CHECKBOX",
    QuestionType.LINEAR_SCALE: "LINEAR_SCALE",
    QuestionType.GRID: "GRID",
    QuestionType.DATE: "DATE",
    QuestionType.TIME: "TIME",
    QuestionType.RATING: "RATING",
}

TEXT_TYPES: frozenset[int] = frozenset({QuestionType.SHORT_ANSWER, QuestionType.PARAGRAPH})
SINGLE_CHOICE_TYPES: frozenset[int] = frozenset(
    {QuestionType.MULTIPLE_CHOICE, QuestionType.DROPDOWN, QuestionType.LINEAR_SCALE, QuestionType.RATING}
)
# Phần tử không cần điền: 6 = tiêu đề/mô tả, 11 = hình ảnh, 12 = video (8 = ngắt trang xử lý riêng)
STATIC_ITEM_TYPES: frozenset[int] = frozenset({6, 11, 12})
BRANCHING_TYPES: frozenset[int] = frozenset({QuestionType.MULTIPLE_CHOICE, QuestionType.DROPDOWN})


class NavigationAction(StrEnum):
    NEXT_PAGE = "NEXT_PAGE"
    SUBMIT = "SUBMIT"
    GO_TO_PAGE = "GO_TO_PAGE"


class EmailCollectionMode(StrEnum):
    NONE = "NONE"
    VERIFIED = "VERIFIED"  # yêu cầu đăng nhập Google (raw[1][10][6] == 2)
    RESPONDER_INPUT = "RESPONDER_INPUT"  # người trả lời tự nhập emailAddress (raw[1][10][6] == 3)


class ValidationKind(StrEnum):
    NUMBER = "NUMBER"
    LENGTH = "LENGTH"
    CHECKBOX = "CHECKBOX"
    EMAIL = "EMAIL"
    URL = "URL"
    REGEX = "REGEX"


class QuestionValidation(BaseModel):
    """Quy tắc kiểm tra dữ liệu gốc của câu hỏi trong Google Form (meta[4])."""

    kind: ValidationKind
    min_value: float | None = None
    max_value: float | None = None
    integer_only: bool = True
    min_length: int | None = None
    max_length: int | None = None
    min_checked: int | None = None
    max_checked: int | None = None
    custom_error: str | None = None


def decode_jump(code: int | None) -> tuple[NavigationAction, int | None]:
    """Chuyển mã rẽ nhánh thô thành (hành động, section_item_id đích)."""
    if code is None or code == 0 or code in (JUMP_NEXT_PAGE, JUMP_UNCONFIRMED):
        return NavigationAction.NEXT_PAGE, None
    if code == JUMP_SUBMIT:
        return NavigationAction.SUBMIT, None
    if code > 0:
        return NavigationAction.GO_TO_PAGE, code
    return NavigationAction.NEXT_PAGE, None


class ParsedOption(BaseModel):
    label: str
    value: str
    is_other: bool = False
    jump_to_section_id: int | None = None


class ParsedSection(BaseModel):
    page_index: int = Field(ge=0)
    section_item_id: int | None = None
    title: str
    description: str | None = None
    # Hành động sau khi hoàn thành trang này (nếu không có câu hỏi rẽ nhánh nào kích hoạt)
    navigation_action: NavigationAction = NavigationAction.NEXT_PAGE
    jump_to_section_id: int | None = None


class ParsedQuestion(BaseModel):
    item_id: int
    entry_id: str
    title: str
    description: str | None = None
    type_id: int
    type_name: str
    page_index: int = Field(ge=0)
    is_required: bool = False
    options: list[ParsedOption] = Field(default_factory=list)
    # Linear scale
    scale_low_label: str | None = None
    scale_high_label: str | None = None
    # Grid: mỗi hàng được tách thành một ParsedQuestion riêng với entry_id riêng
    grid_item_id: int | None = None
    grid_title: str | None = None
    row_label: str | None = None
    # True với Checkbox và Checkbox Grid
    is_multi_select: bool = False
    # Ràng buộc kiểm tra dữ liệu gốc của Google Form (mặc định None để tương thích DB cũ)
    validation: QuestionValidation | None = None

    @property
    def has_other(self) -> bool:
        return any(option.is_other for option in self.options)

    @property
    def choice_options(self) -> list[ParsedOption]:
        """Các lựa chọn thông thường (không gồm ô "Mục khác")."""
        return [option for option in self.options if not option.is_other]

    @property
    def is_text(self) -> bool:
        return self.type_id in TEXT_TYPES

    @property
    def is_single_choice(self) -> bool:
        return self.type_id in SINGLE_CHOICE_TYPES or (
            self.type_id == QuestionType.GRID and not self.is_multi_select
        )


class UnsupportedItem(BaseModel):
    """Câu hỏi kiểu app chưa điền được (VD tải tệp lên). Bắt buộc mà bỏ qua thì Google từ chối mọi phản hồi."""

    item_id: int
    title: str
    type_id: int
    page_index: int
    is_required: bool


class ParsedFormStructure(BaseModel):
    model_config = ConfigDict(use_enum_values=False)

    title: str
    description: str | None = None
    view_url: str
    submit_url: str
    fbzx: str | None = None
    total_pages: int = Field(ge=1)
    sections: list[ParsedSection]
    questions: list[ParsedQuestion]
    # Mặc định rỗng để đọc được cấu trúc đã lưu từ phiên bản cũ
    unsupported_items: list[UnsupportedItem] = Field(default_factory=list)
    # Chế độ thu thập email của Google Form (RISK-003)
    email_collection: EmailCollectionMode = EmailCollectionMode.NONE

    @property
    def blocking_unsupported(self) -> list[UnsupportedItem]:
        return [item for item in self.unsupported_items if item.is_required]

    def get_question(self, entry_id: str) -> ParsedQuestion | None:
        return next((q for q in self.questions if q.entry_id == entry_id), None)

    def page_index_of_section(self, section_item_id: int) -> int | None:
        return next(
            (s.page_index for s in self.sections if s.section_item_id == section_item_id), None
        )

    def questions_on_page(self, page_index: int) -> list[ParsedQuestion]:
        return [q for q in self.questions if q.page_index == page_index]
