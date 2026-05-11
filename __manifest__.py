{

    'name': 'Merge Sale Order',
    'application': True,
    'depends': ['base','mail','hr','product','sale','purchase','stock'],
    'data':[
            'views/sale_order_views.xml',
        ]
}
