from django import forms

from .models import Classe, Raca, Sprite


class PersonagemForm(forms.Form):
    nome = forms.CharField(label="Nome do personagem", min_length=2, max_length=24)
    raca = forms.ModelChoiceField(
        Raca.objects.all(), error_messages={"required": "Escolha uma raça."}
    )
    genero = forms.ChoiceField(
        choices=Sprite.Genero.choices, error_messages={"required": "Escolha o gênero."}
    )
    sprite = forms.ModelChoiceField(
        Sprite.objects.select_related("raca"),
        error_messages={"required": "Escolha a aparência.", "invalid_choice": "Aparência inválida."},
    )
    classe = forms.ModelChoiceField(
        Classe.objects.all(), error_messages={"required": "Escolha uma classe."}
    )

    def clean_nome(self):
        nome = " ".join(self.cleaned_data["nome"].split())
        if len(nome) < 2:
            raise forms.ValidationError("O nome precisa de pelo menos 2 letras.")
        return nome

    def clean(self):
        dados = super().clean()
        sprite, raca, genero = dados.get("sprite"), dados.get("raca"), dados.get("genero")
        if sprite and raca and genero and (sprite.raca_id != raca.pk or sprite.genero != genero):
            self.add_error("sprite", "Essa aparência não combina com a raça e o gênero escolhidos.")
        return dados
