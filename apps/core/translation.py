from modeltranslation.translator import  TranslationOptions,translator
from apps.core.models import PriceDescription,Price

class PriceTranslationOptions(TranslationOptions):
    fields = ('name',)

translator.register(Price,PriceTranslationOptions)

class PriceDescriptionTranslationOptions(TranslationOptions):
    fields = ('name',)

translator.register(PriceDescription,PriceDescriptionTranslationOptions)