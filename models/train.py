import pandas as pd
import numpy as np
import json
import os
import pickle
import sys

# Ensure the current directory is in sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, roc_auc_score, confusion_matrix
from sklearn.preprocessing import LabelEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
import xgboost as xgb
import lightgbm as lgb
from feature_engineering.extractor import extract_features

def evaluate_model(y_true, y_pred, y_prob, n_classes=3):
    acc = accuracy_score(y_true, y_pred)
    prec, rec, f1, _ = precision_recall_fscore_support(y_true, y_pred, average='macro', zero_division=0, labels=np.arange(n_classes))
    # ROC-AUC (One-vs-Rest)
    try:
        roc_auc = roc_auc_score(y_true, y_prob, multi_class='ovr', average='macro', labels=np.arange(n_classes))
    except:
        roc_auc = 0.0
    cm = confusion_matrix(y_true, y_pred, labels=np.arange(n_classes)).tolist()
    
    # Class-specific prec/rec
    class_prec, class_rec, _, _ = precision_recall_fscore_support(y_true, y_pred, average=None, zero_division=0, labels=np.arange(n_classes))
    
    return {
        'accuracy': acc,
        'precision': prec,
        'recall': rec,
        'f1_score': f1,
        'roc_auc': roc_auc,
        'confusion_matrix': cm,
        'class_precision': class_prec.tolist(),
        'class_recall': class_rec.tolist()
    }

def train_models():
    os.makedirs('reports', exist_ok=True)
    os.makedirs('models/saved', exist_ok=True)
    
    print("Loading raw data...")
    # Prioritize user's haptic_data.csv over extracted dashboard data
    data_path = 'haptic_data.csv' if os.path.exists('haptic_data.csv') else 'data/dataset.csv'
    df = pd.read_csv(data_path)
    
    print("Extracting features...")
    features_df = extract_features(df)
    features_df.to_csv('data/extracted_features.csv', index=False)
    
    groups = features_df['group_id']
    X = features_df.drop(['state', 'group_id'], axis=1)
    y = features_df['state']
    
    le = LabelEncoder()
    y_encoded = le.fit_transform(y)
    
    # 1. Feature Reduction (RFECV)
    print("Performing Recursive Feature Elimination (RFECV)...")
    from sklearn.model_selection import StratifiedGroupKFold
    from sklearn.feature_selection import RFECV
    from imblearn.over_sampling import SMOTE
    from imblearn.pipeline import Pipeline as ImbPipeline
    import warnings
    warnings.filterwarnings('ignore')

    cv = StratifiedGroupKFold(n_splits=5)
    
    # Base estimator for RFECV
    rf_base = RandomForestClassifier(n_estimators=50, random_state=42, n_jobs=-1)
    rfecv = RFECV(estimator=rf_base, step=5, cv=cv, scoring='f1_macro', n_jobs=-1)
    rfecv.fit(X, y_encoded, groups=groups)
    
    selected_features = X.columns[rfecv.support_].tolist()
    print(f"RFECV selected {len(selected_features)} features out of {X.shape[1]}")
    X_selected = X[selected_features]
    
    # Baseline comparison (raw mean features only)
    baseline_features = [c for c in X.columns if 'mean' in c]
    X_baseline = X[baseline_features]
    
    # 2. Cross Validation for true metrics (preventing data leakage)
    print("Running Stratified GroupKFold Cross Validation...")
    
    models = {
        'LogisticRegression': LogisticRegression(max_iter=2000),
        'RandomForest': RandomForestClassifier(n_estimators=100, random_state=42),
        'XGBoost': xgb.XGBClassifier(use_label_encoder=False, eval_metric='mlogloss', random_state=42),
        'LightGBM': lgb.LGBMClassifier(random_state=42, verbose=-1)
    }
    
    cv_results = {name: [] for name in models.keys()}
    cv_baseline = []
    
    # K-Fold loop to safely compute metrics
    for train_idx, test_idx in cv.split(X_selected, y_encoded, groups):
        # We need to apply SMOTE only to the training set within each fold
        smote = SMOTE(random_state=42, k_neighbors=min(1, min(np.bincount(y_encoded[train_idx])) - 1) if min(np.bincount(y_encoded[train_idx])) > 1 else 1)
        
        # Baseline eval
        X_b_train, X_b_test = X_baseline.iloc[train_idx], X_baseline.iloc[test_idx]
        y_b_train, y_b_test = y_encoded[train_idx], y_encoded[test_idx]
        if min(np.bincount(y_b_train)) > 1:
            X_b_train_res, y_b_train_res = smote.fit_resample(X_b_train, y_b_train)
        else:
            X_b_train_res, y_b_train_res = X_b_train, y_b_train
        rf_b = RandomForestClassifier(n_estimators=50, random_state=42)
        rf_b.fit(X_b_train_res, y_b_train_res)
        cv_baseline.append(precision_recall_fscore_support(y_b_test, rf_b.predict(X_b_test), average='macro', zero_division=0)[2])
        
        # Models eval
        X_train, X_test = X_selected.iloc[train_idx], X_selected.iloc[test_idx]
        if min(np.bincount(y_encoded[train_idx])) > 1:
            X_train_res, y_train_res = smote.fit_resample(X_train, y_encoded[train_idx])
        else:
            X_train_res, y_train_res = X_train, y_encoded[train_idx]
            
        for name, model in models.items():
            model.fit(X_train_res, y_train_res)
            y_pred = model.predict(X_test)
            if hasattr(model, "predict_proba"):
                y_prob = model.predict_proba(X_test)
            else:
                y_prob = np.zeros((len(X_test), len(le.classes_)))
            metrics = evaluate_model(y_encoded[test_idx], y_pred, y_prob, n_classes=len(le.classes_))
            cv_results[name].append(metrics)
            
    # Aggregate CV results
    aggregated_results = {}
    best_model_name = None
    best_f1 = 0
    
    for name in models.keys():
        f1_scores = [m['f1_score'] for m in cv_results[name]]
        avg_f1 = np.mean(f1_scores)
        aggregated_results[name] = {
            'f1_score': avg_f1,
            'accuracy': np.mean([m['accuracy'] for m in cv_results[name]]),
            'roc_auc': np.mean([m['roc_auc'] for m in cv_results[name]]),
            'confusion_matrix': cv_results[name][0]['confusion_matrix'], # Sample from fold 1
            'class_precision': np.mean([m['class_precision'] for m in cv_results[name]], axis=0).tolist()
        }
        if avg_f1 > best_f1:
            best_f1 = avg_f1
            best_model_name = name

    baseline_f1_avg = np.mean(cv_baseline)
    
    print(f"Best model: {best_model_name} with CV F1={best_f1:.4f} (Baseline: {baseline_f1_avg:.4f})")
    
    # 3. Final Model Training on ALL data (for production use)
    print("Training final model on full dataset...")
    smote_final = SMOTE(random_state=42, k_neighbors=min(1, min(np.bincount(y_encoded)) - 1) if min(np.bincount(y_encoded)) > 1 else 1)
    X_final_res, y_final_res = smote_final.fit_resample(X_selected, y_encoded)
    
    best_model = models[best_model_name]
    best_model.fit(X_final_res, y_final_res)
    
    with open('models/saved/best_model.pkl', 'wb') as f:
        pickle.dump(best_model, f)
    with open('models/saved/label_encoder.pkl', 'wb') as f:
        pickle.dump(le, f)
    with open('models/saved/feature_names.json', 'w') as f:
        json.dump(selected_features, f)
        
    metrics_report = {
        'baseline_f1': float(baseline_f1_avg),
        'engineered_f1': float(best_f1),
        'best_model': best_model_name,
        'results': aggregated_results,
        'classes': le.classes_.tolist(),
        'n_features_selected': len(selected_features)
    }
    
    with open('reports/metrics.json', 'w') as f:
        json.dump(metrics_report, f, indent=2)
        
    with open('reports/confusion_matrix.json', 'w') as f:
        json.dump({
            'matrix': aggregated_results[best_model_name]['confusion_matrix'],
            'classes': le.classes_.tolist()
        }, f, indent=2)
        
    print("Training pipeline complete.")

if __name__ == "__main__":
    train_models()
