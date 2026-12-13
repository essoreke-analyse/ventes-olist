-- Une ligne par paiement (une commande peut être payée en plusieurs fois ou avec plusieurs moyens).
select
    order_id                           as id_commande,
    payment_sequential::int            as numero_paiement,
    case payment_type
        when 'credit_card' then 'Carte de crédit'
        when 'boleto' then 'Boleto'
        when 'voucher' then 'Bon d''achat'
        when 'debit_card' then 'Carte de débit'
        else 'Non défini'
    end                                as moyen_paiement,
    payment_installments::int          as nombre_echeances,
    payment_value::numeric(12, 2)      as montant
from {{ source('brut', 'paiements') }}
