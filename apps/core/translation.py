from modeltranslation.translator import TranslationOptions, translator

from apps.storage.models import Plan, PlanItem


class PlanTranslationOptions(TranslationOptions):
    fields = ("name",)


translator.register(Plan, PlanTranslationOptions)


class PlanItemTranslationOptions(TranslationOptions):
    fields = ("feature",)


translator.register(PlanItem, PlanItemTranslationOptions)
