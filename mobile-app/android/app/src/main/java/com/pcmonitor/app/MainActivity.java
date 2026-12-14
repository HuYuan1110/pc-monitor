package com.pcmonitor.app;

import android.os.Bundle;
import android.webkit.ValueCallback;
import android.webkit.WebView;

import androidx.activity.OnBackPressedCallback;

import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    /**
     * v4.0.1: Capacitor/AndroidX 使用 OnBackPressedDispatcher，直接覆写
     * Activity.onBackPressed() 在真机上不会被调用，必须用回调拦截。
     * 驾驶舱打开时 window.__pbGoBack() 返回 true -> 消费按键，不退出 APP；
     * 其他页面返回 false -> 临时关闭本回调并重新分发，让系统正常退出。
     */
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // v4.6.0：安全模式信任局域网自签证书（仅私有 IP 放行，公网仍严格校验）
        Bridge secBridge = getBridge();
        if (secBridge != null && secBridge.getWebView() != null) {
            secBridge.setWebViewClient(new SecureWebViewClient(secBridge));
        }

        final OnBackPressedCallback[] holder = new OnBackPressedCallback[1];
        holder[0] = new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                Bridge bridge = getBridge();
                WebView webView = (bridge == null) ? null : bridge.getWebView();
                if (webView == null) {
                    exitDefault(this);
                    return;
                }
                webView.evaluateJavascript(
                    "(function(){try{return (window.__pbGoBack&&window.__pbGoBack())?'CONSUMED':'EXIT'}catch(e){return 'EXIT'}})()",
                    new ValueCallback<String>() {
                        @Override
                        public void onReceiveValue(String value) {
                            // v4.2.6-fix：JS 直接返回明确字符串 'CONSUMED'/'EXIT'，
                            // evaluateJavascript 回调值是带引号的 JSON 字符串，
                            // 用 contains 兜底所有系统版本，避免 boolean 判断出错
                            // 导致真机返回键误退出 APP。
                            String v = (value == null) ? "" : value;
                            final boolean consumed = v.contains("CONSUMED");
                            runOnUiThread(new Runnable() {
                                @Override
                                public void run() {
                                    if (!consumed) exitDefault(holder[0]);
                                }
                            });
                        }
                    }
                );
            }
        };
        getOnBackPressedDispatcher().addCallback(this, holder[0]);
    }

    private void exitDefault(OnBackPressedCallback cb) {
        cb.setEnabled(false);
        getOnBackPressedDispatcher().onBackPressed();
    }
}
