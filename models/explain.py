import shap
import pickle
import pandas as pd
import json
import numpy as np
import sys
import os

# Ensure the current directory is in sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def explain_model():
    print("Explaining model...")
    with open('models/saved/best_model.pkl', 'rb') as f:
        model = pickle.load(f)
        
    X = pd.read_csv('data/extracted_features.csv')
    if 'state' in X.columns:
        X = X.drop('state', axis=1)
    
    # We will use TreeExplainer for tree models, or kernel explainer
    # Let's take a sample to speed up
    X_sample = X.sample(min(100, len(X)), random_state=42)
    
    try:
        explainer = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(X_sample)
        
        # Format feature importances
        # average absolute SHAP value per feature
        if isinstance(shap_values, list):
            # multi-class: calculate mean abs across all classes and samples
            mean_abs_shap = np.mean([np.abs(sv).mean(axis=0) for sv in shap_values], axis=0)
        else:
            if len(shap_values.shape) == 3: # Some models return (samples, features, classes)
                mean_abs_shap = np.mean(np.abs(shap_values), axis=(0, 2))
            else:
                mean_abs_shap = np.abs(shap_values).mean(axis=0)
            
        importance_df = pd.DataFrame({
            'feature': X.columns,
            'importance': mean_abs_shap
        }).sort_values('importance', ascending=False)
        
        top_features = importance_df.head(20).to_dict(orient='records')
        
        with open('reports/feature_importance.json', 'w') as f:
            json.dump(top_features, f, indent=2)
            
        # Optional: per-class SHAP values for the frontend
        # Assuming binary or multiclass
        if isinstance(shap_values, list) and len(shap_values) > 1:
            class_0_shap = np.abs(shap_values[0]).mean(axis=0)
            class_shap_df = pd.DataFrame({'feature': X.columns, 'importance': class_0_shap}).sort_values('importance', ascending=False)
            with open('reports/shap_values.json', 'w') as f:
                json.dump(class_shap_df.head(10).to_dict(orient='records'), f, indent=2)
        else:
            with open('reports/shap_values.json', 'w') as f:
                json.dump(top_features[:10], f, indent=2)
            
        print("SHAP explanation complete.")
    except Exception as e:
        print(f"Error in SHAP explanation: {e}")
        # Fallback to model feature importances
        if hasattr(model, 'feature_importances_'):
            importances = model.feature_importances_
            importance_df = pd.DataFrame({
                'feature': X.columns,
                'importance': importances
            }).sort_values('importance', ascending=False)
            
            top_features = importance_df.head(20).to_dict(orient='records')
            with open('reports/feature_importance.json', 'w') as f:
                json.dump(top_features, f, indent=2)
                
            with open('reports/shap_values.json', 'w') as f:
                json.dump(top_features[:10], f, indent=2)

if __name__ == "__main__":
    explain_model()
