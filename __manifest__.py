{
    'name': 'Purchase Margin Extension',
    'version': '1.0.0',
    'category': 'Purchases',
    'summary': 'Ajoute le calcul de marge sur les lignes de commande ainsi que sur le bon imprimé achat avec estimation du taux de marge et de marque',
    'description': """
Purchase Margin Extension
=========================
Ce module étend le module **Purchase** pour afficher les marges unitaires et totales sur les lignes de commande achat et calcul le taux de marge et de marque d'une commande.
    """,
    'author': 'Amoua Yao',
    'website': 'https://github.com/AmouaYao',
    'license': 'LGPL-3',
    'depends': ['purchase'],
    'data': [
        'views/purchase_order_line_inherit_view.xml',
        'reports/purchase_order_verification_report.xml',
    ],
    'application': False,
    'installable': True,
    'auto_install': False,
}
