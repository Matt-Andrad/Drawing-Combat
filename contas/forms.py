from django import forms
from django.contrib.auth.password_validation import validate_password


class CadastroForm(forms.Form):
    email = forms.EmailField(label="Seu e-mail")
    senha = forms.CharField(
        label="Crie uma senha (8 ou mais caracteres)", widget=forms.PasswordInput, max_length=128
    )
    confirmar = forms.CharField(
        label="Repita a senha", widget=forms.PasswordInput, max_length=128
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean(self):
        dados = super().clean()
        senha = dados.get("senha")
        if senha:
            if senha != dados.get("confirmar"):
                self.add_error("confirmar", "As senhas não são iguais.")
            try:
                validate_password(senha)
            except forms.ValidationError as erro:
                self.add_error("senha", erro)
        return dados


class CodigoForm(forms.Form):
    codigo = forms.RegexField(
        r"^\d{6}$",
        label="Código de 6 números",
        error_messages={"invalid": "O código tem 6 números."},
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "one-time-code"}),
    )


class EntrarForm(forms.Form):
    email = forms.EmailField(label="E-mail")
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput, max_length=128)
