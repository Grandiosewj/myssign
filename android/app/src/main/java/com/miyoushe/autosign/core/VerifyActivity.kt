package com.miyoushe.autosign.core

import android.annotation.SuppressLint
import android.app.Activity
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient

/** 人机验证页：WebView 加载极验滑块，用户完成后回传 validate。 */
class VerifyActivity : Activity() {

    private class Bridge {
        @JavascriptInterface
        fun onResult(validate: String) {
            VerifyFlow.reportResult(validate)
        }

        @JavascriptInterface
        fun onFail() {
            VerifyFlow.reportResult(null)
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val gt = intent.getStringExtra("gt") ?: ""
        val challenge = intent.getStringExtra("challenge") ?: ""
        val web = WebView(this)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.addJavascriptInterface(Bridge(), "Bridge")
        web.webViewClient = object : WebViewClient() {
            override fun onPageFinished(view: WebView?, url: String?) {
                val js = "start('${gt.replace("'", "\\'")}'," +
                         "'${challenge.replace("'", "\\'")}');"
                web.evaluateJavascript(js, null)
            }
        }
        web.webChromeClient = WebChromeClient()
        web.loadDataWithBaseURL("https://webstatic.mihoyo.com/", CAPTCHA_HTML,
                                "text/html", "utf-8", null)
        setContentView(web)
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        VerifyFlow.reportResult(null)
        super.onBackPressed()
    }

    companion object {
        private val CAPTCHA_HTML = """
            <!DOCTYPE html><html><head><meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>body{margin:0;padding:24px;background:#f5f6fa;font-family:sans-serif}
            h3{color:#34495e}#captcha{margin-top:16px}</style>
            </head><body>
            <h3>检测到人机验证，请完成下方滑块验证</h3>
            <div id="captcha"></div>
            <script src="https://static.geetest.com/static/tools/gt.js"></script>
            <script>
            function start(gt, challenge){
              try {
                window.initGeetest({
                  gt: gt, challenge: challenge, offline: false,
                  new_captcha: true, product: 'bind', width: '100%'
                }, function(captchaObj){
                  captchaObj.appendTo('#captcha');
                  captchaObj.onReady(function(){});
                  captchaObj.onSuccess(function(){
                    var v = captchaObj.getValidate();
                    if (v) { Bridge.onResult(v); } else { Bridge.onFail(); }
                  });
                  captchaObj.onError(function(){ Bridge.onFail(); });
                });
              } catch(e) { Bridge.onFail(); }
            }
            </script></body></html>
        """.trimIndent()
    }
}
