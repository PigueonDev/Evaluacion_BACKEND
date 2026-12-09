package cl.sgr.android;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

final class SgrUi {
    static final int RED = 0xff802b35;
    static final int WINE = 0xff50222b;
    static final int INK = 0xff292228;
    static final int MUTED = 0xff675b62;
    static final int PAPER = 0xfff7f5f3;
    static final int SURFACE = Color.WHITE;
    static final int LINE = 0xffe5dddf;
    static final int TINT = 0xfff5e9eb;
    static final int GOLD = 0xffffd5a2;
    static final int PALE = 0xfff1dce1;
    static final int ERROR = 0xff8c292c;

    enum Tone { PRIMARY, SECONDARY, TEXT }

    private final Context context;

    SgrUi(Context context) { this.context = context; }

    int dp(int size) { return Math.round(size * context.getResources().getDisplayMetrics().density); }

    LinearLayout column() {
        LinearLayout view = new LinearLayout(context);
        view.setOrientation(LinearLayout.VERTICAL);
        return view;
    }

    TextView text(String label, int size, int color, boolean bold) {
        TextView view = new TextView(context);
        view.setText(label);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setTypeface(Typeface.create("sans-serif", bold ? Typeface.BOLD : Typeface.NORMAL));
        view.setLineSpacing(dp(2), 1);
        return view;
    }

    GradientDrawable shape(int fill, int radius, int stroke) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(fill);
        shape.setCornerRadius(dp(radius));
        if (stroke != Color.TRANSPARENT) shape.setStroke(dp(1), stroke);
        return shape;
    }

    Drawable pressable(int fill, int radius, int stroke, int ripple) {
        StateListDrawable body = new StateListDrawable();
        body.addState(new int[]{android.R.attr.state_focused}, shape(fill, radius, RED));
        body.addState(new int[]{}, shape(fill, radius, stroke));
        return new RippleDrawable(ColorStateList.valueOf(ripple), body, shape(Color.WHITE, radius, Color.TRANSPARENT));
    }

    Button button(String label, Tone tone, Runnable click) {
        Button button = new Button(context);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextSize(15);
        button.setMinHeight(dp(48));
        button.setMinimumHeight(dp(48));
        button.setMinWidth(0);
        button.setMinimumWidth(0);
        button.setPadding(dp(14), dp(9), dp(14), dp(9));
        button.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        button.setStateListAnimator(null);
        boolean primary = tone == Tone.PRIMARY;
        int fill = primary ? RED : tone == Tone.SECONDARY ? SURFACE : Color.TRANSPARENT;
        int stroke = tone == Tone.SECONDARY ? LINE : Color.TRANSPARENT;
        button.setBackground(pressable(fill, 14, stroke, primary ? 0x33ffffff : 0x22802b35));
        button.setTextColor(primary ? Color.WHITE : RED);
        button.setOnClickListener(v -> click.run());
        return button;
    }

    void icon(Button button, int res, int color, int size, boolean above) {
        Drawable icon = context.getDrawable(res).mutate();
        icon.setTint(color);
        icon.setBounds(0, 0, dp(size), dp(size));
        button.setCompoundDrawablePadding(dp(above ? 3 : 8));
        if (above) button.setCompoundDrawables(null, icon, null, null);
        else button.setCompoundDrawablesRelative(icon, null, null, null);
    }

    TextView label(String label, int color) {
        TextView view = text(label, 13, color, true);
        view.setGravity(Gravity.START);
        return view;
    }
}
