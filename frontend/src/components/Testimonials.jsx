import { motion } from "framer-motion";
import { Sparkles } from "lucide-react";

const reviews = [
  { text: "They serve the best chicken 65 and best biryani I have tasted in a long time. The friendly staff took great care of us, and the clean environment made the entire experience wonderful.", author: "Raju Potharaju · Google" },
  { text: "Paneer Biryani excellent great taste… Delivery on time thank you so much", author: "Ritesh Jha · Google" },
  { text: "Biryani and starters are nice for non veg lovers.", author: "Manish K · Google" }
];

export default function Testimonials() {
  return (
    <section className="py-32 px-10 md:px-20 text-center relative overflow-hidden bg-heritage-stone/30">
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-px bg-gradient-to-r from-transparent via-heritage-gold/20 to-transparent" />
      
      <div className="max-w-2xl mx-auto mb-20 space-y-6">
         <div className="flex flex-col items-center gap-4">
            <div className="flex gap-1 text-heritage-gold">
               {[1,2,3,4,5].map(i => <Sparkles key={i} size={14} fill="currentColor" />)}
            </div>
            <div className="flex items-center gap-3">
               <span className="text-3xl font-serif italic text-heritage-espresso">4.2/5</span>
               <div className="h-4 w-px bg-heritage-espresso/10" />
               <span className="text-[10px] font-black uppercase tracking-[0.3em] text-heritage-espresso/70">Google Rating</span>
            </div>
         </div>
         <h2 className="text-4xl md:text-5xl font-serif italic text-heritage-espresso leading-tight">What Customers Say</h2>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-12 max-w-7xl mx-auto">
        {reviews.map((rev, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.2, duration: 0.6 }}
            viewport={{ once: true }}
            className="flex flex-col items-center group"
          >
            <div className="text-heritage-gold text-5xl mb-6 opacity-30 italic font-serif group-hover:opacity-100 transition-opacity">"</div>
            <p className="text-heritage-espresso/70 text-lg mb-8 leading-relaxed font-medium italic text-balance">
              {rev.text}
            </p>
            <div className="h-px w-8 bg-heritage-gold/40 mb-4" />
            <span className="text-[10px] font-black uppercase tracking-[0.3em] text-heritage-espresso/70">{rev.author}</span>
          </motion.div>
        ))}
      </div>
    </section>
  );
}
