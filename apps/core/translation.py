from modeltranslation.translator import  TranslationOptions,translator
from apps.core.models import PlanItem,Plan

class PlanTranslationOptions(TranslationOptions):
    fields = ('name',)

translator.register(Plan,PlanTranslationOptions)

class PlanItemTranslationOptions(TranslationOptions):
    fields = ('feature',)

translator.register(PlanItem,PlanItemTranslationOptions)