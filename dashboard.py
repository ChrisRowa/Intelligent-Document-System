"""
Dash Analytics Dashboard for IPCV System
Visualizes document processing trends and extraction accuracy
Uses lazy imports to prevent blocking server startup.
"""
from pathlib import Path
import os


def create_dashboard(server):
    """Integrate Dash dashboard into existing Flask server (lazy-loaded)"""
    try:
        from dash import Dash, html, dcc, Output, Input
        import plotly.express as px
        import pandas as pd
        from config import OUTPUT_DIR
    except ImportError as e:
        # If Dash/Plotly not available, return None gracefully
        import logging
        logging.getLogger(__name__).warning(f"Dashboard unavailable: {e}")
        return None

    dash_app = Dash(
        __name__,
        server=server,
        url_base_pathname='/dashboard/',
        assets_folder='static',
        suppress_callback_exceptions=True
    )

    dash_app.layout = html.Div(
        style={
            'padding': '20px',
            'backgroundColor': '#F9FAFB',
            'fontFamily': 'Inter, sans-serif',
            'minHeight': '100vh',
        },
        children=[
            html.H2(
                "Intelligence Insights Dashboard",
                style={'textAlign': 'left', 'color': '#111827', 'fontWeight': '700',
                       'marginBottom': '20px', 'fontSize': '24px'}
            ),

            html.Div(
                style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '20px'},
                children=[
                    html.Div(
                        style={'backgroundColor': 'white', 'padding': '20px',
                               'borderRadius': '12px', 'boxShadow': '0 4px 6px -1px rgba(0,0,0,0.1)'},
                        children=[dcc.Graph(id='doc-type-dist', style={'height': '400px'})]
                    ),
                    html.Div(
                        style={'backgroundColor': 'white', 'padding': '20px',
                               'borderRadius': '12px', 'boxShadow': '0 4px 6px -1px rgba(0,0,0,0.1)'},
                        children=[dcc.Graph(id='confidence-trend', style={'height': '400px'})]
                    ),
                ]
            ),

            html.Div(style={'marginTop': '30px'}, children=[
                html.H4("Aggregate System Statistics",
                        style={'color': '#111827', 'fontWeight': '600', 'marginBottom': '15px'}),
                dcc.Interval(id='interval-component', interval=5000, n_intervals=0),
                html.Div(id='stats-container')
            ])
        ]
    )

    @dash_app.callback(
        [Output('doc-type-dist', 'figure'),
         Output('confidence-trend', 'figure'),
         Output('stats-container', 'children')],
        [Input('interval-component', 'n_intervals')]
    )
    def update_metrics(n):
        from config import OUTPUT_DIR
        summary_files = sorted(OUTPUT_DIR.glob('summary_*.csv'))

        if not summary_files:
            empty_fig = px.pie(names=['No Data Yet'], values=[1])
            empty_fig.update_layout(paper_bgcolor='#F9FAFB', plot_bgcolor='#F9FAFB')
            return empty_fig, empty_fig, html.P("Waiting for processing to complete...")

        try:
            df = pd.read_csv(summary_files[-1])

            # Figure 1: Document Type Distribution
            doc_counts = df['document_type'].value_counts().reset_index()
            doc_counts.columns = ['document_type', 'count']
            type_fig = px.pie(
                doc_counts, names='document_type', values='count',
                title="Document Type Distribution",
                color_discrete_sequence=['#1E40AF', '#3B82F6', '#10B981', '#F59E0B', '#6B7280']
            )
            type_fig.update_layout(paper_bgcolor='white', plot_bgcolor='white',
                                   margin=dict(t=50, b=20, l=20, r=20))

            # Figure 2: Confidence Scores
            conf_col = 'classification_confidence' if 'classification_confidence' in df.columns else df.columns[0]
            conf_fig = px.histogram(
                df, x=conf_col, title="AI Confidence Distribution",
                nbins=20, color_discrete_sequence=['#1E40AF']
            )
            conf_fig.update_layout(paper_bgcolor='white', plot_bgcolor='white',
                                   margin=dict(t=50, b=20, l=20, r=20))

            # Stats
            avg_conf = df[conf_col].mean() * 100 if conf_col in df.columns else 0
            success_rate = (df['processing_status'] == 'Success').mean() * 100 if 'processing_status' in df.columns else 100

            stats = html.Div(
                style={'padding': '20px', 'backgroundColor': '#fff', 'borderRadius': '12px',
                       'boxShadow': '0 1px 3px rgba(0,0,0,0.1)', 'marginTop': '15px'},
                children=[
                    html.Div(style={'display': 'flex', 'gap': '20px'}, children=[
                        html.Div([html.Small("Total Documents"), html.H5(f"{len(df)}")], style={'flex': 1}),
                        html.Div([html.Small("Avg Confidence"), html.H5(f"{avg_conf:.1f}%")], style={'flex': 1}),
                        html.Div([html.Small("Success Rate"), html.H5(f"{success_rate:.1f}%")], style={'flex': 1}),
                    ])
                ]
            )

            return type_fig, conf_fig, stats

        except Exception as e:
            print(f"Dashboard Update Error: {e}")
            return {}, {}, html.Div(f"Error: {str(e)}")

    return dash_app
