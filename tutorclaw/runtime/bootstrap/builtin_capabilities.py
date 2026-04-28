"""Built-in capability class paths."""

BUILTIN_CAPABILITY_CLASSES: dict[str, str] = {
    "chat": "tutorclaw.capabilities.chat:ChatCapability",
    "deep_solve": "tutorclaw.capabilities.deep_solve:DeepSolveCapability",
    "deep_question": "tutorclaw.capabilities.deep_question:DeepQuestionCapability",
    "deep_research": "tutorclaw.capabilities.deep_research:DeepResearchCapability",
    "math_animator": "tutorclaw.capabilities.math_animator:MathAnimatorCapability",
}
